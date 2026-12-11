# A protocol method that takes no parameter, implemented by a property, a callable field or
# __getattr__ and called at once without arguments: the call reads the callable where CPython
# reads it (protocol_field_lookup.py, protocol_field_starred.py and protocol_field_value.py are
# rejected: an argument that runs code, a star, or the method read as a value)
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def one() -> int:
    print("one")
    return 1


def two() -> int:
    print("two")
    return 2


class Prop:
    @property
    def f(self) -> Callable[[], int]:
        print("getter")
        return one


class Field:
    def __init__(self) -> None:
        self.f: Callable[[], int] = two


class Fallback:
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("getattr", name)
        return one


def run(p: P) -> int:
    print("run")
    return p.f() + 10


field = Field()
ps: list[P] = [Prop(), field, Fallback()]
for p in ps:
    print(run(p))
field.f = one
print(ps[1].f())
