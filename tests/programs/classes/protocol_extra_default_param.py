# An implementation with extra trailing parameters that have defaults, called through the protocol
from typing import Protocol


class Greet(Protocol):
    def hello(self, name: str) -> str: ...


class Polite:
    def hello(self, name: str = "friend", punct: str = "!") -> str:
        return "Hello, " + name + punct


g: Greet = Polite()
print(g.hello("ann"))
