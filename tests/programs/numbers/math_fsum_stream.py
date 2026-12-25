# math.fsum() adds each item of a generator or a generator expression as it comes, as CPython's
# math_fsum does: an intermediate overflow is raised at the item that causes it, before the items
# after it are made (#2256: they were all made first, into a list). So are an iterator object's
# items. A list's items are unchanged.
import math
from typing import Iterator


def floats() -> Iterator[float]:
    yield 1e308
    yield 1e308
    print("after the overflow")
    yield 1.0
    yield 2.0


def ints(n: int) -> Iterator[int]:
    for i in range(n):
        print("int", i)
        yield i


def item(x: float) -> float:
    print("item", x)
    return x


def fails(n: int) -> Iterator[float]:
    for i in range(n):
        if i == 2:
            raise ValueError("no item 2")
        yield i / 2


class Yields:
    def __iter__(self) -> Iterator[float]:
        yield -1e308
        yield -1e308
        print("Yields after the overflow")
        yield 1.0


class Steps:
    def __init__(self) -> None:
        self.n = 0

    def __iter__(self) -> "Steps":
        return self

    def __next__(self) -> float:
        self.n += 1
        if self.n > 4:
            raise StopIteration
        print("Steps", self.n)
        return 1e308 if self.n < 4 else 0.5


def objects() -> None:
    # (an object that iterates itself, or whose __iter__ is a generator)
    for which in range(3):
        steps = Steps()
        try:
            if which == 0:
                print(math.fsum(Yields()))
            elif which == 1:
                print(math.fsum(steps))
            else:
                print(math.fsum(x / 2 for x in steps))
        except OverflowError as e:
            print("objects OverflowError", e, steps.n)
        if which > 0:
            print("the rest", math.fsum(steps), steps.n)


def closes(tag: str) -> Iterator[float]:
    try:
        yield 1e308
        yield 1e308
        print(tag, "after the overflow")
        yield 1.0
    finally:
        print(tag, "closed")


def call() -> None:
    try:
        print(math.fsum(floats()))
    except OverflowError as e:
        print("call OverflowError", e)
    # (the call's own generator is closed where the overflow is raised; a variable's stays open)
    try:
        print(math.fsum(closes("call")))
    except OverflowError as e:
        print("call OverflowError", e)
    g = closes("variable")
    try:
        print(math.fsum(g))
    except OverflowError as e:
        print("variable OverflowError", e)
    print("still open")
    g.close()


def variable() -> None:
    g = floats()
    try:
        print(math.fsum(g))
    except OverflowError as e:
        print("variable OverflowError", e)
    print("variable left", list(g))


def expression() -> None:
    try:
        print(math.fsum(x for x in floats()))
    except OverflowError as e:
        print("expression OverflowError", e)
    try:
        print(math.fsum(item(x) for x in [1e308, 1e308, 1.0]))
    except OverflowError as e:
        print("expression OverflowError", e)
    try:
        print(math.fsum(map(item, [-1e308, -1e308, 1.0])))
    except OverflowError as e:
        print("map OverflowError", e)


def after_try() -> None:
    # (a try statement earlier in the function: the compiler types the generator expression in a
    # dry run, whose own landing block must leave nothing behind for this function's)
    try:
        print(int("7"))
    except ValueError as e:
        print("ValueError", e)
    print(math.fsum(ints(3)))
    print(math.fsum(x * 0.5 for x in ints(4) if x > 0))


def before_try() -> None:
    print(math.fsum(x for x in ints(2)))
    try:
        print(math.fsum(fails(4)))
    except ValueError as e:
        print("ValueError", e)
    finally:
        print("finally")


def numbers() -> None:
    print(math.fsum(x for x in range(5)), math.fsum(x > 1 for x in range(4)), math.fsum(0.1 for _ in range(10)))
    print(math.fsum(x * y for x in [1, 2] for y in [0.5, 1.5] if x != y), math.fsum(v for v in {1: 0.5, 2: 1.5}.values()))
    print(math.fsum(x for x in [1e100, 1.0, -1e100]), math.fsum(x for x in [math.inf, 1.0, math.inf]))
    print(math.isnan(math.fsum(x for x in [math.nan, 1.0, math.inf])))
    try:
        print(math.fsum(item(x) for x in [math.inf, -math.inf, 3.0]))
    except ValueError as e:
        print("ValueError", e)
    total = 0.0
    for i in range(3):
        total += math.fsum(x * i for x in fails(2))
    print(total, math.fsum(math.fsum(x for x in fails(2)) for _ in range(3)), math.fsum(x for x in fails(0)))


def lists() -> None:
    xs = [1e308, 1e308, 1.0]
    try:
        print(math.fsum(xs))
    except OverflowError as e:
        print("list OverflowError", e)
    print(math.fsum([0.1] * 10), math.fsum([1, 2, 3]), math.fsum((1.5, 2.5)), math.fsum([x * 2.0 for x in range(3)]))


call()
variable()
expression()
after_try()
before_try()
objects()
numbers()
lists()
g = floats()
try:
    print(math.fsum(g))
except OverflowError as e:
    print("module OverflowError", e)
print(next(g), next(g, -1.0), next(g, -1.0))
