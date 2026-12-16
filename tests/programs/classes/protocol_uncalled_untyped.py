from typing import Any, Protocol, TypeVar

T = TypeVar("T")


class P(Protocol):
    def name(self) -> str: ...
    def same(self, other: object) -> bool: ...
    def take(self, x: Any) -> Any: ...
    def ident(self, x: T) -> T: ...


class C:
    def __init__(self, v: int) -> None:
        self.v = v

    def name(self) -> str:
        return "c" + str(self.v)

    def same(self, other: object) -> bool:
        return isinstance(other, C) and other.v == self.v

    def take(self, x: Any) -> Any:
        return x

    def ident(self, x: T) -> T:
        return x


c = C(1)
ps: list[P] = [c, C(2)]
print([p.name() for p in ps])
# The methods without fixed types are called on the class itself, not through P: the program
# compiles, as only a call through the protocol needs a table entry for them
print(c.same(C(1)), c.same(5), c.take("t"), c.ident(4))
