# A generator closure whose isinstance() test of a variable of the function around it a yield
# makes stale, as that function binds the variable again (#2276): a union's member, and an
# object of a class narrowed to a subclass, read for a method, a field, a method only the
# subclass has, and a field store. Pystachy read the object as the class tested, a field at the
# wrong class's layout; the read is now tested again: a field or method that only the subclass
# has raises CPython's AttributeError for another class's object, and a method both classes
# define with one return type is called on the object as it is.
from typing import Iterator


class Node:
    def name(self) -> str:
        return "node"


class Leaf(Node):
    def __init__(self, value: int) -> None:
        self.value = value

    def name(self) -> str:
        return "leaf"

    def only(self) -> int:
        return 7


def member(v: int | str) -> list[str]:
    def gen() -> Iterator[str]:
        if isinstance(v, str):
            yield "a"
            yield v.upper()
    g = gen()
    out = [next(g)]
    v = 5
    try:
        out.extend(g)
    except AttributeError as e:
        out.append("AttributeError " + str(e))
    return out


def field() -> list[int]:
    x: Node = Leaf(3)

    def gen() -> Iterator[int]:
        if isinstance(x, Leaf):
            yield 0
            yield x.value
    g = gen()
    res = [next(g)]
    x = Node()
    try:
        res.extend(g)
    except AttributeError as e:
        print("AttributeError", e)
    return res


def methods() -> list[str]:
    x: Node = Leaf(1)

    def gen() -> Iterator[str]:
        if isinstance(x, Leaf):
            yield "0"
            yield x.name()
            yield str(x.only())
    g = gen()
    res = [next(g)]
    x = Node()
    try:
        res.extend(g)
    except AttributeError as e:
        print("AttributeError", e)
    return res


def store(swap: bool) -> list[int]:
    x: Node = Leaf(1)

    def gen() -> Iterator[int]:
        if isinstance(x, Leaf):
            yield 0
            x.value = 9
            yield 1
    g = gen()
    res = [next(g)]
    keep = x
    if swap:
        x = Leaf(2)
    res.extend(g)
    if isinstance(keep, Leaf) and isinstance(x, Leaf):
        res.append(keep.value)
        res.append(x.value)
    return res


print(member("x"))
print(field())
print(methods())
print(store(False), store(True))
