# A local annotated with a visitor method's own type variable (#962, as mypy's accept() methods
# write it): def accept(self, visitor: Visitor[T]) -> T: ret: T = visitor.visit_extra(self).
# The class of the visitor argument binds T (class Show(SyntheticVisitor[str])), through each
# generic base in turn, as it binds what accept() returns, so the local is a str there
from typing import Generic, TypeVar

T = TypeVar("T")


class Visitor(Generic[T]):
    def visit_leaf(self, t: "Leaf") -> T:
        raise NotImplementedError

    def visit_pair(self, t: "Pair") -> T:
        raise NotImplementedError


class SyntheticVisitor(Visitor[T]):
    def visit_extra(self, t: "Extra") -> T:
        raise NotImplementedError


class Node:
    def accept(self, visitor: Visitor[T]) -> T:
        raise NotImplementedError


class Leaf(Node):
    def __init__(self, n: int) -> None:
        self.n = n

    def accept(self, visitor: Visitor[T]) -> T:
        return visitor.visit_leaf(self)


class Pair(Node):
    def __init__(self, a: Node, b: Node) -> None:
        self.a = a
        self.b = b

    def accept(self, visitor: Visitor[T]) -> T:
        result: T = visitor.visit_pair(self)
        return result


class Extra(Node):
    def __init__(self, inner: Node) -> None:
        self.inner = inner

    def accept(self, visitor: Visitor[T]) -> T:
        assert isinstance(visitor, SyntheticVisitor)
        ret: T = visitor.visit_extra(self)
        return ret


class Show(SyntheticVisitor[str]):
    def visit_leaf(self, t: Leaf) -> str:
        return "leaf" + str(t.n)

    def visit_pair(self, t: Pair) -> str:
        return "(" + t.a.accept(self) + " " + t.b.accept(self) + ")"

    def visit_extra(self, t: Extra) -> str:
        return "[" + t.inner.accept(self) + "]"


class Size(SyntheticVisitor[int]):
    def visit_leaf(self, t: Leaf) -> int:
        return t.n

    def visit_pair(self, t: Pair) -> int:
        return t.a.accept(self) + t.b.accept(self)

    def visit_extra(self, t: Extra) -> int:
        return 10 * t.inner.accept(self)


class Leaves(SyntheticVisitor[list[Leaf]]):
    def visit_leaf(self, t: Leaf) -> list[Leaf]:
        return [t]

    def visit_pair(self, t: Pair) -> list[Leaf]:
        return t.a.accept(self) + t.b.accept(self)

    def visit_extra(self, t: Extra) -> list[Leaf]:
        return t.inner.accept(self)


tree = Pair(Extra(Pair(Leaf(1), Leaf(2))), Extra(Leaf(3)))
print(tree.accept(Show()), tree.accept(Size()), [x.n for x in tree.accept(Leaves())])
