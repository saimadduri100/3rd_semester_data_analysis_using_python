# powergrid_ml_pipeline.py
# Full ML pipeline for predicting cost & timeline overruns and hotspot classification
# Path to dataset (as provided): "C:\Users\likit\Downloads\datasets\power_grid_projects_complete_dataset.csv"

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from sklearn.model_selection import train_test_split, GridSearchCV, cross_val_score, KFold
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler, LabelEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.multioutput import MultiOutputRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, accuracy_score, classification_report, confusion_matrix
from sklearn.feature_selection import RFE
from sklearn.linear_model import Ridge
import joblib
import shap
# from lime import lime_tabular  # optional, enable if you want LIME explanations

# -----------------------------
# 1) Data Loading
# -----------------------------
DATA_PATH = "/content/power_grid_projects_complete_dataset.csv"

assert os.path.exists(DATA_PATH), f"Dataset not found at {DATA_PATH}"

df = pd.read_csv(DATA_PATH)
print("Initial data shape:", df.shape)
display(df.head())

# -----------------------------
# 2) Data Preprocessing
# -----------------------------

# 2.1 Identify target columns
TARGETS = ["cost_overrun_percentage", "time_overrun_percentage"]


# 2.2 Drop / mark any leakage columns if present: e.g., don't use 'total_cost_lakhs' if it is computed after completion.
# Adjust this list depending on your dataset columns. The next variable lists example columns to drop:
leakage_cols = []  # fill if necessary, e.g. ['completion_time_months', 'total_cost_lakhs'] if they should not be used
# NOTE: If you're predicting percentage overruns derived from those columns, ensure you do not include direct derivations.

# 2.3 Basic cleaning
df = df.copy()
# Strip whitespace in column names
df.columns = df.columns.str.strip()

# If any duplicate project_id rows:
if "project_id" in df.columns:
    df = df.drop_duplicates(subset=["project_id"])
print("After dedup:", df.shape)

# 2.4 Separate features and targets
# Ensure the target columns exist
for t in TARGETS:
    if t not in df.columns:
        raise KeyError(f"Target column '{t}' not found in dataset.")

X = df.drop(columns=TARGETS + leakage_cols, errors="ignore")
y = df[TARGETS].copy()

# 2.5 Hotspot category (as requested) — add to y / dataset
def hotspot_label(row, cost_thr=15.0, time_thr=20.0):
    cost = row["cost_overrun_percentage"]
    time = row["time_overrun_percentage"]
    if (pd.notna(cost) and pd.notna(time)) and (cost > cost_thr and time > time_thr):
        return "High Risk"
    elif pd.notna(cost) and cost > cost_thr:
        return "Cost Hotspot"
    elif pd.notna(time) and time > time_thr:
        return "Timeline Hotspot"
    else:
        return "Normal"


# Create hotspot in the original df for later classification
df["hotspot_category"] = df.apply(
    lambda r: hotspot_label({
        "cost_overrun_percentage": r["cost_overrun_percentage"],
        "time_overrun_percentage": r["time_overrun_percentage"]
    }),
    axis=1
)


# -----------------------------
# 2.6 Handling missing values, outliers, encoding, feature engineering
# -----------------------------

# Utility: detect categorical vs numeric
def detect_column_types(df):
    # Heuristic: object, category -> categorical
    cat_cols = list(df.select_dtypes(include=["object", "category"]).columns)
    num_cols = list(df.select_dtypes(include=[np.number]).columns)
    # Remove project_id if present
    if "project_id" in cat_cols:
        cat_cols.remove("project_id")
    return num_cols, cat_cols

num_cols, cat_cols = detect_column_types(X)
print("Numeric cols:", len(num_cols), "Categorical cols:", len(cat_cols))

# Remove identifiers from features (but keep if you want to join later)
feature_id_cols = ["project_id"]
X = X.drop(columns=[c for c in feature_id_cols if c in X.columns], errors="ignore")

# A minimal feature engineering example:
# - create total_estimated_cost = material_cost_lakhs + labour_cost_lakhs if present
if set(["material_cost_lakhs", "labour_cost_lakhs"]).issubset(X.columns):
    X["estimated_cost_lakhs"] = X["material_cost_lakhs"] + X["labour_cost_lakhs"]
    if "material_cost_lakhs" not in num_cols:
        num_cols.append("material_cost_lakhs")
    if "labour_cost_lakhs" not in num_cols:
        num_cols.append("labour_cost_lakhs")
    if "estimated_cost_lakhs" not in num_cols:
        num_cols.append("estimated_cost_lakhs")

# Update types after engineering
num_cols, cat_cols = detect_column_types(X)

# For categorical columns with many levels you may want to reduce cardinality
# Example: group rare levels into 'Other' for vendor or region columns
def reduce_cardinality(series, top_k=10):
    top = series.value_counts().nlargest(top_k).index
    return series.where(series.isin(top), other="Other")

# Example usage (uncomment and adapt):
# if 'vendor_name' in X.columns:
#     X['vendor_name'] = reduce_cardinality(X['vendor_name'], top_k=20)

# -----------------------------
# Pipeline: Imputation, Encoding, Scaling
# -----------------------------
numeric_transformer = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler())
])

# For categoricals: use one-hot encoding for low-cardinality, ordinal or target encoding for high-cardinality.
# We'll use OneHotEncoder with handle_unknown="ignore" for simplicity
categorical_transformer = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))
])


preprocessor = ColumnTransformer(
    transformers=[
        ("num", numeric_transformer, num_cols),
        ("cat", categorical_transformer, cat_cols),
    ],
    remainder="drop"  # drop other columns
)

# Build a unified pipeline for regressors
regressor_pipeline = Pipeline(steps=[
    ("preprocessor", preprocessor),
    # RFE/feature selection will be applied after transforming (we'll do it manually to inspect features)
])

# Fit-transform to get feature matrix ready for feature selection
X_processed = regressor_pipeline.named_steps["preprocessor"].fit_transform(X)
# Get feature names after transformation (important for RFE interpretability)
ohe = regressor_pipeline.named_steps["preprocessor"].named_transformers_.get("cat").named_steps["onehot"]
try:
    ohe_feature_names = list(regressor_pipeline.named_steps["preprocessor"].named_transformers_["cat"].named_steps["onehot"].get_feature_names_out(cat_cols))
except Exception:
    ohe_feature_names = []
processed_feature_names = num_cols + ohe_feature_names
print("Processed feature matrix shape:", X_processed.shape)
print("Number of processed features:", len(processed_feature_names))

# -----------------------------
# 3) RFE (Recursive Feature Elimination)
# -----------------------------
# We'll use a RandomForestRegressor as the estimator inside RFE; since RandomForestRegressor supports multioutput,
# RFE can be applied to multi-output Y directly. For speed, we will RFE on a single target (cost_overrun_pct),
# then apply the same features to both regressors. Alternatively, you can use feature_importances_ from RF.

rfe_estimator = RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1)
# Convert y[target] to numpy array for RFE
y_cost = y["cost_overrun_percentage"].values
# Use RFE to select top k features
k_features = min(30, X_processed.shape[1])  # choose top 30 or fewer if fewer features exist
rfe = RFE(estimator=rfe_estimator, n_features_to_select=k_features, step=0.1)
rfe.fit(X_processed, y_cost)
selected_mask = rfe.support_
selected_features = [f for f, s in zip(processed_feature_names, selected_mask) if s]
print(f"Selected top {len(selected_features)} features by RFE:")
print(selected_features)

# Reduce X_processed to selected features
X_selected = X_processed[:, selected_mask]

# -----------------------------
# 4) Train/Test Split
# -----------------------------
X_train, X_test, y_train, y_test = train_test_split(X_selected, y, test_size=0.2, random_state=42)
print("Train/test shapes:", X_train.shape, X_test.shape, y_train.shape, y_test.shape)

# -----------------------------
# 5) Base Model - MultiOutput Regressor
# -----------------------------
base_reg = RandomForestRegressor(n_estimators=300, random_state=42, n_jobs=-1)
multi_reg = MultiOutputRegressor(base_reg)
multi_reg.fit(X_train, y_train)
y_pred = multi_reg.predict(X_test)

# Evaluate regression with MAE per target
mae_cost = mean_absolute_error(y_test["cost_overrun_percentage"], y_pred[:, 0])
mae_time = mean_absolute_error(y_test["time_overrun_percentage"], y_pred[:, 1])
print(f"MAE (cost_overrun_pct): {mae_cost:.4f}")
print(f"MAE (time_overrun_pct): {mae_time:.4f}")

# Cross-validated MAE (neg_mean_absolute_error)
cv = KFold(n_splits=5, shuffle=True, random_state=42)
cv_scores = cross_val_score(multi_reg, X_selected, y, scoring="neg_mean_absolute_error", cv=cv, n_jobs=-1)
print("CV neg MAE scores:", cv_scores)
print("CV MAE mean:", -np.mean(cv_scores))

# -----------------------------
# 6) Hotspot Classification Model
# -----------------------------
# Use the hotspot_category we created earlier
clf_df = df.copy()
# Recreate input features for classifier pipeline (same transformations)
X_clf_raw = clf_df.drop(columns=TARGETS + leakage_cols + ["hotspot_category"] + feature_id_cols, errors="ignore")
y_clf = clf_df["hotspot_category"].astype(str)

# Transform features using the same preprocessor (fit on X prior)
X_clf_processed = regressor_pipeline.named_steps["preprocessor"].transform(X_clf_raw)
# Reduce to selected features mask
X_clf_selected = X_clf_processed[:, selected_mask]

# Encode labels
label_encoder = LabelEncoder()
y_clf_encoded = label_encoder.fit_transform(y_clf)  # e.g., Normal=0, Cost Hotspot=1, ...

# Train/test split for classifier (same split ratio)
Xc_train, Xc_test, yc_train, yc_test = train_test_split(X_clf_selected, y_clf_encoded, test_size=0.2, random_state=42)
clf = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1)
clf.fit(Xc_train, yc_train)
yc_pred = clf.predict(Xc_test)

print("Hotspot classification accuracy:", accuracy_score(yc_test, yc_pred))
print("Classification report:\n", classification_report(yc_test, yc_pred, target_names=label_encoder.classes_))
# Cross-validation for classification model
cv_scores_clf = cross_val_score(clf, X_clf_selected, y_clf_encoded, cv=5, scoring="accuracy", n_jobs=-1)
print("CV accuracy scores (classifier):", cv_scores_clf)
print("Mean CV accuracy (classifier):", np.mean(cv_scores_clf))

# -----------------------------
# 7) Data Visualization
# -----------------------------
# Feature importances (aggregated)
importances = np.mean([est.feature_importances_ for est in clf.estimators_], axis=0) if hasattr(clf, "estimators_") else clf.feature_importances_
# Map back to feature names (selected_features list)
feat_imp = pd.Series(importances, index=selected_features).sort_values(ascending=False)
print("Top 10 features for classifier:")
print(feat_imp.head(10))

# Plot distribution of targets and hotspot classes
plt.figure(figsize=(12,4))
plt.subplot(1,2,1)
sns.histplot(df["cost_overrun_percentage"].dropna(), kde=True)
plt.title("Cost Overrun % distribution")
plt.subplot(1,2,2)
sns.histplot(df["time_overrun_percentage"].dropna(), kde=True)
plt.title("Timeline Delay % distribution")
plt.tight_layout()
plt.show()

plt.figure(figsize=(6,4))
sns.countplot(y=df["hotspot_category"], order=df["hotspot_category"].value_counts().index)
plt.title("Hotspot category counts")
plt.xticks(rotation=45)
plt.show()

# -----------------------------
# 8) Explainability with SHAP (for tree-based models)
# -----------------------------
# Use a single-tree explainer for the RandomForestClassifier or RandomForestRegressor
# For regression: explain the first target using one RandomForest
explainer_reg = shap.TreeExplainer(multi_reg.estimators_[0])  # explains first target estimator
# Use a small sample for SHAP to reduce compute
sample_idx = np.random.choice(X_test.shape[0], size=min(100, X_test.shape[0]), replace=False)
shap_values = explainer_reg.shap_values(X_test[sample_idx])
# Plot summary (requires matplotlib)
shap.summary_plot(shap_values, features=X_test[sample_idx], feature_names=selected_features)

# For classifier:
explainer_clf = shap.TreeExplainer(clf)
shap_values_clf = explainer_clf.shap_values(Xc_test[:100])
# summary plot for class 0
shap.summary_plot(shap_values_clf, features=Xc_test[:100], feature_names=selected_features)

# (Optional) LIME: you can instantiate lime_tabular.LimeTabularExplainer on X_train and then explain instances.

# -----------------------------
# 9) Save artifacts and final training dataset
# -----------------------------
# Save processed dataset with hotspot and encoded label
df_out = df.copy()
# Add label-encoded hotspot if you want
df_out["hotspot_label_encoded"] = label_encoder.transform(df_out["hotspot_category"].astype(str))
OUT_CSV = Path(DATA_PATH).with_name("powergrid_training_dataset_with_hotspot_from_pipeline.csv")
df_out.to_csv(OUT_CSV, index=False)
print("Saved processed dataset to:", OUT_CSV)

# Save models and preprocessor
MODEL_DIR = Path(DATA_PATH).with_name("powergrid_models")
MODEL_DIR.mkdir(parents=True, exist_ok=True)
joblib.dump(multi_reg, MODEL_DIR / "multioutput_regressor.joblib")
joblib.dump(clf, MODEL_DIR / "hotspot_classifier.joblib")
joblib.dump(regressor_pipeline.named_steps["preprocessor"], MODEL_DIR / "preprocessor.joblib")
joblib.dump(rfe, MODEL_DIR / "rfe_selector.joblib")
joblib.dump(label_encoder, MODEL_DIR / "hotspot_label_encoder.joblib")
print("Saved models to:", MODEL_DIR)

# -----------------------------
# 10) Quick evaluation prints (MAE and more)
# -----------------------------
print(f"Final MAE for cost_overrun_pct: {mae_cost:.4f}")
print(f"Final MAE for timeline_delay_pct: {mae_time:.4f}")
print("Hotspot classifier accuracy:", accuracy_score(yc_test, yc_pred))

# You can now load models and preprocessor for inference:
# preprocessor = joblib.load(MODEL_DIR / "preprocessor.joblib")
# rfe = joblib.load(MODEL_DIR / "rfe_selector.joblib")
# multi_reg = joblib.load(MODEL_DIR / "multioutput_regressor.joblib")
# clf = joblib.load(MODEL_DIR / "hotspot_classifier.joblib")
# label_encoder = joblib.load(MODEL_DIR / "hotspot_label_encoder.joblib")

# ---------------
# End of pipeline
# ---------------