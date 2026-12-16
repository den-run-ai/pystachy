# error: 'Hook' object has no method '__eq__'
# CPython finds object.__eq__ and returns NotImplemented for this operand.
from typing import Callable, Protocol


class P(Protocol):
    def __eq__(self, n: int) -> bool: ...


def fake(n: int) -> bool:
    return True


class Hook:
    def __getattr__(self, name: str) -> Callable[[int], bool]:
        print("hook", name)
        return fake


def check(p: P) -> None:
    print(p.__eq__(1))


check(Hook())
