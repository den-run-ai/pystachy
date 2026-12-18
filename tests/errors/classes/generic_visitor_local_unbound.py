# error: TypeVar 'T' is only supported in the annotations of a module-level function's parameters and return
# A local annotated with a visitor method's own type variable, where the visitor's class derives
# from the generic class without type arguments (class Plain(Visitor)) and so binds nothing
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


class Plain(Visitor):
    def visit_leaf(self, t: Leaf) -> str:
        return "leaf" + str(t.n)


print(Leaf(3).accept(Plain()))
