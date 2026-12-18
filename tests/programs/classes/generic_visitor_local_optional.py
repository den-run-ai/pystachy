# A local annotated with a visitor method's type variable takes a binding that may be None, or
# a union, as it is: None stays None, and each member keeps its type
from typing import Generic, TypeVar

T = TypeVar("T")


class Visitor(Generic[T]):
    def visit_leaf(self, t: "Leaf") -> T:
        raise NotImplementedError


class Leaf:
    def __init__(self, n: int) -> None:
        self.n = n

    def accept(self, visitor: Visitor[T]) -> T:
        ret: T = visitor.visit_leaf(self)
        return ret


class Name(Visitor[str | None]):
    def visit_leaf(self, t: Leaf) -> str | None:
        return None if t.n == 0 else "leaf" + str(t.n)


class Value(Visitor[int | str]):
    def visit_leaf(self, t: Leaf) -> int | str:
        if t.n > 9:
            return "many"
        return t.n


print(Leaf(0).accept(Name()), Leaf(2).accept(Name()))
small = Leaf(3).accept(Value())
large = Leaf(30).accept(Value())
print(small, type(small).__name__, large, type(large).__name__)
