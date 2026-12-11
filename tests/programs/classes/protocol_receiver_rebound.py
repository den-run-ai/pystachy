# The method is looked up on box.g before its argument runs, and that argument rebinds box.g
from typing import Protocol


class Greeter(Protocol):
    def greet(self, name: str) -> str: ...


class En:
    def greet(self, name: str) -> str:
        return "hi " + name


class Fr:
    def greet(self, name: str) -> str:
        return "salut " + name


class Box:
    def __init__(self, g: Greeter) -> None:
        self.g = g


box = Box(En())


def swap() -> str:
    box.g = Fr()
    return "bob"


print(box.g.greet(swap()))
print(box.g.greet("ann"))
