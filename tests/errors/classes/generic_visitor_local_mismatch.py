# error: expected int, got str (compiling Leaf.accept(Wrong) for the call at
# A local annotated with a visitor method's own type variable, which the visitor's class binds
# to an int (class Wrong(Visitor[int])), given the str that its visit method returns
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


class Wrong(Visitor[int]):
    def visit_leaf(self, t: Leaf):
        return "leaf" + str(t.n)


print(Leaf(3).accept(Wrong()))
