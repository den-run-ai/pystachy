# A method of a generic class that returns the class's own type variable and calls itself before
# a return statement (#962): def fold(self, node) -> T. What the receiver's class binds T to
# (class Sum(Fold[int])) is what the recursive call returns. Its returns give that type as an
# annotation would: a subclass's object for a base class, an int for int | None, an empty list
from typing import Generic, TypeVar

T = TypeVar("T")


class Node:
    def __init__(self, value: int, kids: list["Node"]) -> None:
        self.value = value
        self.kids = kids


class Fold(Generic[T]):
    def leaf(self, value: int) -> T:
        raise NotImplementedError

    def add(self, a: T, b: T) -> T:
        raise NotImplementedError

    def fold(self, node: Node) -> T:
        acc = self.leaf(node.value)
        for kid in node.kids:
            acc = self.add(acc, self.fold(kid))
        return acc


class Sum(Fold[int]):
    def leaf(self, value: int) -> int:
        return value

    def add(self, a: int, b: int) -> int:
        return a + b


class Path(Fold[str]):
    def leaf(self, value: int) -> str:
        return str(value)

    def add(self, a: str, b: str) -> str:
        return a + "/" + b


class Values(Fold[list[int]]):
    def leaf(self, value: int) -> list[int]:
        return [value]

    def add(self, a: list[int], b: list[int]) -> list[int]:
        return b + a


class Shape:
    def __init__(self, n: int) -> None:
        self.n = n

    def name(self) -> str:
        return "shape"


class Leaf(Shape):
    def name(self) -> str:
        return "leaf"


class Pair(Shape):
    def __init__(self, a: Shape, b: Shape) -> None:
        super().__init__(a.n + b.n)
        self.a = a
        self.b = b

    def name(self) -> str:
        return "pair(" + self.a.name() + "," + self.b.name() + ")"


class Build(Generic[T]):
    def one(self, n: int) -> T:
        raise NotImplementedError

    def two(self, a: T, b: T) -> T:
        raise NotImplementedError

    def build(self, depth: int) -> T:
        if depth > 0:
            sub = self.build(depth - 1)
            return self.two(sub, self.one(depth))
        return self.one(0)


class Shapes(Build[Shape]):
    def one(self, n: int) -> Leaf:
        return Leaf(n)

    def two(self, a: Shape, b: Shape) -> Pair:
        return Pair(a, b)


class Maybe(Build[int | None]):
    def one(self, n: int) -> int:
        return n

    def two(self, a: int | None, b: int | None) -> int | None:
        if a is None or b is None or a + b > 4:
            return None
        return a + b


class Gather(Generic[T]):
    def gather(self, depth: int) -> T:
        if depth == 0:
            return []
        rest = self.gather(depth - 1)
        return self.more(rest, depth)

    def more(self, rest: T, depth: int) -> T:
        raise NotImplementedError


class Ints(Gather[list[int]]):
    def more(self, rest: list[int], depth: int) -> list[int]:
        return rest + [depth]


class Deep(Gather[list[int]]):
    def gather(self, depth: int) -> list[int]:
        if depth > 3:
            return super().gather(3)
        return super().gather(depth)

    def more(self, rest: list[int], depth: int) -> list[int]:
        return [depth] + rest


tree = Node(1, [Node(2, [Node(4, [])]), Node(3, [])])
print(Sum().fold(tree), Path().fold(tree), Values().fold(tree))
s = Shapes().build(2)
print(s.name(), s.n, Maybe().build(2), Maybe().build(3))
print(Ints().gather(3), Deep().gather(9))
