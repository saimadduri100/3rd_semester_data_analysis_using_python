class student:
    species="Mammal"

    def __init__(self, name, age):

       self.name = name
       self.age = age
pupil1 = student("Santhosh",19)
pupil2 = student("Chitti",18)
pupil3 = student("Harshi",18)

print(pupil1.name,pupil1.age,pupil1.species)
print(pupil2.name,pupil2.age,pupil2.species)
print(pupil3.name,pupil3.age,pupil3.species)

