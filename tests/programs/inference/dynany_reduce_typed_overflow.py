# pystachy: dynamic-any
# fsum() of Any items reports an intermediate overflow at the item that causes it, as CPython's
# math_fsum does: no later item is taken or made a float, whether a typed module or this one sums
import math
from typing import Any, Iterator

import typedreduce


class Loud:
    def __float__(self) -> float:
        print("float called")
        return 1.0


def gen() -> Iterator[Any]:
    yield 1e308
    yield 1e308
    print("after")
    yield "x"


def run(label: str, f: Any, data: Any) -> None:
    try:
        print(label, f(data))
    except (OverflowError, TypeError) as e:
        print(label, type(e).__name__, e)


items: list[Any] = [1e308, 1e308, Loud()]
run("typed generator", typedreduce.total, gen())
run("typed list", typedreduce.total, items)
run("own generator", math.fsum, gen())
run("own list", math.fsum, items)
fine: list[Any] = [1e308, -1e308, Loud(), 0.5]
run("typed fine", typedreduce.total, fine)
run("own fine", math.fsum, fine)
