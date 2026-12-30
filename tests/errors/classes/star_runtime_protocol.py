# error: unpacking a list[str] into the arguments of __main__.Greeter.greet() is not supported (a tuple's items are)
# a run-time pack into a method reached through a Protocol (or an ABC) parameter is not supported
from abc import ABC, abstractmethod
from typing import Protocol


class Greeter(Protocol):
    def greet(self, name: str, punct: str = "!") -> str: ...


class Shape(ABC):
    @abstractmethod
    def scale(self, k: int, j: int = 1) -> int: ...


class Hello:
    def greet(self, name: str, punct: str = "!") -> str:
        return "hello " + name + punct


class Sq(Shape):
    def scale(self, k: int, j: int = 1) -> int:
        return k * j * 2


def use(g: Greeter, s: Shape, words: list[str], ks: list[int]) -> None:
    print(g.greet(*words))
    print(s.scale(*ks))


use(Hello(), Sq(), ["ann"], [3])
use(Hello(), Sq(), ["bob", "?"], [3, 4])
