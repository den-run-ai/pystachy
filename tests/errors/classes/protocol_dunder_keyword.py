# error: P.__getitem__() of a protocol value takes its arguments by position (an implementation may name its parameters otherwise)
from typing import Protocol


class P(Protocol):
    def __getitem__(self, key: int) -> str: ...


p: P = {1: "one"}
print(p[1])
print(p.__getitem__(key=1))  # CPython: TypeError, dict.__getitem__() takes no keyword arguments
