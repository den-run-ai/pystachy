# A stored generator expression that tests a parameter which a later statement binds reads the
# parameter when it runs, as CPython's does, where it can only start once that statement has
# run: the expression is assigned to a name that nothing else in the function names until then
# (#2265). Its tests of the parameter then hold for as long as it runs. v0.14.0-rc.1 compiled
# these so; a first cut of rc.2 took the value from where the expression is written.
from collections.abc import Iterator


class Node:
    def __init__(self, v: int) -> None:
        self.v = v


class Leaf(Node):
    def __init__(self, v: int) -> None:
        super().__init__(v)
        self.value = v * 100


def optional_loop(n: int | None, m: int | None) -> list[int]:
    g = (n + y for x in [1] if n is not None for y in [1, 2])
    n = m
    return list(g)


def union_loop(n: int | str, m: int | str) -> list[int]:
    g = (n + y for x in [1] if isinstance(n, int) for y in [1, 2])
    n = m
    return list(g)


def class_loop(node: Node, other: Node) -> list[int]:
    g = (node.value + y for x in [1] if isinstance(node, Leaf) for y in [1, 2])
    node = other
    return list(g)


def after_statements(n: int | None, k: int) -> list[int]:
    g: Iterator[int] = (n + y for x in [1, 2] if n is not None for y in [1, 2])
    i = 0
    while i < k:
        i += 1
    if i > 1:
        n = i * 100
    out = [next(g, -1)]
    out.extend(g)
    return out


def generator_owner(n: int | None, m: int | None) -> Iterator[list[int]]:
    g = (0 if n is None else n + y for y in [1, 2])
    yield [0]
    n = m
    yield list(g)


def with_lambda(n: int | None, m: int | None) -> list[int]:
    g = ((lambda k: k + (n or 0))(y) for x in [1] if n is not None for y in [1, 2])
    n = m
    return list(g)


def iterable_lambda(n: str | None, m: str | None) -> list[str]:
    # (the lambda is the function's own: the first iterable is evaluated where the expression is)
    g = (n + str(y) for x in sorted([1], key=lambda k: k + len(n or "")) if n is not None for y in [1, 2])
    n = m
    return list(g)


print(optional_loop(5, 10), optional_loop(None, 10), optional_loop(5, None))
print(union_loop(5, 10), union_loop("a", 10), union_loop(5, "a"))
print(class_loop(Leaf(1), Leaf(3)), class_loop(Node(1), Leaf(3)), class_loop(Leaf(1), Node(3)))
print(after_statements(5, 1), after_statements(5, 3), after_statements(None, 3), after_statements(None, 1))
print(list(generator_owner(5, 10)), list(generator_owner(None, 10)), list(generator_owner(5, None)))
print(with_lambda(5, 10), with_lambda(None, 10), with_lambda(5, None))
print(iterable_lambda("a", "b"), iterable_lambda(None, "b"), iterable_lambda("a", None))
