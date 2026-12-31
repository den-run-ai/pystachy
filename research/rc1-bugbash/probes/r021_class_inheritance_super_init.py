class Base:
    def __init__(self, name: str) -> None:
        self.name = name
    def hello(self) -> str:
        return "hi " + self.name

class Child(Base):
    def __init__(self, name: str, age: int) -> None:
        super().__init__(name)
        self.age = age
    def hello(self) -> str:
        return super().hello() + f" ({self.age})"

print(Child("z", 3).hello(), isinstance(Child("a", 1), Base))
