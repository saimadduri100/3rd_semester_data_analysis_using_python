class Animal:
    def _init_(self,name):
        self.name=name
    def eat(self):
        print(f"{self.name} is eating.")
    def sleep(self):
        print(f"{self.name} is sleeping.")
# class dog(animal):
#     def _init_(self,name,breed):
#         super()._init_(name)
#         self.breed=breed
#     def bark(self):
#         print(f"{self.name} (a {self.breed}) barks : Woof! Woof!")

# class cat(animal):
#     def _init_(self,name,color):
#         super()._init_(name)
#         self.color=color
#     def bark(self):
#         print(f"{self.name} (a {self.breed}) barks : Woof! Woof!")
#     def meow(self):
#         print(f"{self.name} (a{self.color} cat) meows: Meow!")
    

        

class Panda(Animal):
    def __init__(self, name, breed):
        super().__init__(name)
        self.breed = breed

    def bark(self):
        print(f"{self.name} (a {self.breed}) barks: Huff! Huff!")

class Puppy(Animal):
    def __init__(self, name, breed):
        super().__init__(name)
        self.breed = breed

    def bark(self):
        print(f"{self.name} (a {self.breed}) barks: Bow! Bow!")

class Chick(Animal):
    def __init__(self, name, breed):
        super().__init__(name)
        self.breed = breed

    def bark(self):
        print(f"{self.name} (a {self.breed}) barks: Chick! Chick!")
#Dmonstration

print("\n---Inheritance Demonstration------")
my_dog=Panda("Santhosh","PAndar")
my_cat=Puppy("Mounika","Puppy")
my_bird=chick("Ammu","parrot")
my_dog.eat()
my_dog.bark()
my_dog.sleep()

my_cat.eat()
my_cat.meow()
my_cat.sleep()

my_bird.eat()
my_bird.fly()
my_bird.sleep()
