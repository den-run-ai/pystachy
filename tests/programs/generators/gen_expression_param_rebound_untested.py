# A stored generator expression that reads a parameter of an optional, union or class type and
# does not test it reads the parameter where the generator runs, after the function bound it
# again (#2265): also where a for clause follows an if clause that does not name the parameter,
# and where the function is a generator. No test of the generator's own could be stale there.
from collections.abc import Iterator


class Node:
    def __init__(self, v: int) -> None:
        self.v = v


class Leaf(Node):
    pass


def loop_after_other_filter(n: int | None) -> list[str]:
    g = (str(n) + str(y) for x in [1, 2] if x > 1 for y in [10, 20])
    out = [next(g)]
    n = None
    return out + list(g)


def nested_loops(n: Node) -> list[int]:
    g = (n.v + x + y for x in [1, 2] for y in [10, 20])
    out = [next(g)]
    n = Leaf(100)
    return out + list(g)


def generator_owner(n: int | None) -> Iterator[list[str]]:
    g = (str(n) + str(x) for x in [1, 2, 3])
    out = [next(g)]
    n = None
    yield out + list(g)


def generator_owner_class(n: Node) -> Iterator[list[int]]:
    g = (n.v + x for x in [1, 2, 3])
    out = [next(g)]
    n = Leaf(10)
    yield out + list(g)


print(loop_after_other_filter(5), nested_loops(Node(1)))
print(list(generator_owner(5)), list(generator_owner_class(Node(1))))
