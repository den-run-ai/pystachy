from abc import ABC, abstractmethod

class Animal(ABC):
    @abstractmethod
    def sound(self) -> str: ...
    def speak(self) -> str:
        return self.sound() * 2

class Dog(Animal):
    def sound(self) -> str:
        return "woof"

print(Dog().speak())
try:
    Animal()
except TypeError:
    print("abstract")
