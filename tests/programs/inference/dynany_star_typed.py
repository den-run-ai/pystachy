# pystachy: dynamic-any
# f(*args, **kwargs) of the program's typed function, lambda, closure or an object's method,
# where a pack is an Any value whose length or keys only run time knows: the callable is read
# first, then bound to the unpacked arguments as a callable held in Any is, with CPython's
# binding errors
from typing import Any


def repeat(n: int, s: str = "-") -> str:
    return s * n


def pair(a: Any, b: Any) -> tuple[Any, Any]:
    return (a, b)


class Shape:
    def __init__(self, k: int) -> None:
        self.k = k

    def scale(self, by: int, extra: int = 0) -> int:
        return self.k * by + extra


class Square(Shape):
    def scale(self, by: int, extra: int = 0) -> int:
        return self.k * by * by + extra


trace: list[str] = []


def args_of(xs: Any) -> Any:
    trace.append("args")
    return xs


def shape(n: int) -> Shape:
    trace.append("callee")
    return Square(n) if n > 1 else Shape(n)


def calls() -> None:
    args: Any = (2, "ab")
    one: Any = [3]
    kw: Any = {"s": "z", "n": 2}
    print(repeat(*args), repeat(*one), repeat(**kw), repeat(1, *one[1:], **{"s": "q"}))
    print(pair(*one, *one), pair(*args))
    r = repeat(*args)
    print(r.upper(), len(r))
    offset = 10
    add = lambda p, q: p + q + offset
    print(add(*one, 4))

    def inner(a: int, b: int) -> int:
        return a * b + offset

    print(inner(*args[:1], *one))


def methods() -> None:
    by: Any = (3,)
    print(Shape(2).scale(*by), Square(2).scale(*by, extra=1))
    s = shape(2)
    print(s.scale(*by))
    print(shape(1).scale(*args_of((5,))), trace)


def errors() -> None:
    many: Any = (1, "a", 2, 3)
    none: Any = ()
    bad: Any = {"n": 1, "t": 2}
    for pack in [many, none]:
        try:
            print(repeat(*pack))
        except TypeError as e:
            print("TypeError:", e)
    try:
        print(repeat(**bad))
    except TypeError as e:
        print("TypeError:", e)


calls()
methods()
errors()
