class Car:
    def __init__ (self,make,model,year):
        self.make=make
        self.model=model
        self.year=year

    def start(self):
        return f"The self {self.make} {self.model} {self.model} has been started"

    def stop(self):
        return f"The self {self.make} {self.model} {self.model} has stopped"

car1=Car("Toyota","Corolla",2022)
car2=Car("Audi","F19",2011)

print(car1.start())
print(car2.start())
print(car1.stop())
print(car2.stop())
