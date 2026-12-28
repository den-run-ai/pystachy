# A nested function or lambda that tests a variable of the function around it, then builds a
# list, appends to one or runs a loop, and then reads the variable as the type the test
# showed. The variable is in a cell, which neither a list's write nor the loop's own index
# stores, so the typed-IR check has the test's proof at the read; with the check on by
# default it warned of each of these ("internal check failed"), as v0.14.0-rc.1 did. So where
# the function hands the variable on to one nested deeper (handed_on): that one's environment
# takes the cell's address, which stores nothing in the cell.
from typing import Callable


class Shape:
    def __init__(self, sides: int) -> None:
        self.sides = sides


class Square(Shape):
    def __init__(self, edge: int) -> None:
        super().__init__(4)
        self.edge = edge


def make_formatter(prefix: str | None) -> Callable[[list[str]], str]:
    def fmt(items: list[str]) -> str:
        if prefix is None:
            return ",".join(items)
        out = []
        for it in items:
            out.append(prefix + it)
        return ",".join(out)

    return fmt


def after_a_display(n: str | None) -> int:
    def g() -> int:
        if n is not None:
            xs = [10, 20]
            return len(n) + len(xs)
        return -1

    return g()


def after_an_append(n: str | None, xs: list[int]) -> int:
    def g() -> int:
        if n is not None:
            xs.append(3)
            return len(n) + len(xs)
        return -1

    return g()


def in_a_range_loop(n: str | None) -> int:
    def g() -> int:
        t = 0
        if n is not None:
            for y in range(3):
                t += len(n) + y
        return t

    return g()


def in_a_while_loop(n: str | None) -> int:
    def g() -> int:
        t = 0
        i = 0
        if n is not None:
            while i < 3:
                t += len(n)
                i += 1
        return t

    return g()


def after_a_sibling(n: str | None, xs: list[int]) -> int:
    def bump() -> None:
        xs.append(1)

    def g() -> int:
        if n is not None:
            bump()
            return len(n) + len(xs)
        return -1

    return g()


def handed_on(prefix: str | None, items: list[str]) -> list[str]:
    def mid() -> list[str]:
        def size() -> int:
            return 0 if prefix is None else len(prefix)

        out: list[str] = []
        if prefix is not None:
            for it in items:
                out.append(prefix + it)
        out.append(str(size()))
        return out

    return mid()


def a_class_handed_on(s: Shape) -> int:
    def mid() -> int:
        def sides() -> int:
            return s.sides

        if isinstance(s, Square):
            t = 0
            for y in [10, 20]:
                t += s.edge + y
            return t + sides()
        return -sides()

    return mid()


def a_class_in_a_loop(s: Shape) -> int:
    def g() -> int:
        if isinstance(s, Square):
            t = 0
            for y in [10, 20]:
                t += s.edge + y
            return t
        return -1

    return g()


def a_class_in_a_lambda(s: Shape) -> list[int]:
    g = lambda: [s.edge + y for y in [10, 20]] if isinstance(s, Square) else []
    return g()


def a_union_in_a_loop(v: int | str) -> int:
    def g() -> int:
        t = 0
        if isinstance(v, str):
            for y in [1, 2]:
                t += len(v) + y
        else:
            for y in [1, 2]:
                t += v + y
        return t

    return g()


print(make_formatter("p-")(["a", "b"]), make_formatter(None)(["a", "b"]))
print(after_a_display("ab"), after_a_display(None), after_an_append("ab", [1]), after_an_append(None, []))
print(in_a_range_loop("ab"), in_a_range_loop(None), in_a_while_loop("ab"), in_a_while_loop(None))
print(after_a_sibling("ab", []), after_a_sibling(None, []))
print(handed_on("p", ["a", "b"]), handed_on(None, ["a"]), a_class_handed_on(Square(5)), a_class_handed_on(Shape(3)))
print(a_class_in_a_loop(Square(5)), a_class_in_a_loop(Shape(3)), a_class_in_a_lambda(Square(5)), a_class_in_a_lambda(Shape(3)))
print(a_union_in_a_loop("abc"), a_union_in_a_loop(7))
