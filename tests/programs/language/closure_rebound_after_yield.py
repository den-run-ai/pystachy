# A generator closure that tests a variable of the function around it, yields, and reads the
# variable again (#2276): the function binds the variable again while the generator is
# suspended, and CPython's read finds the new value. Pystachy kept the narrowed type of the
# test and read None as an int: a segmentation fault in v0.13.0 and v0.14.0. The yield makes
# the test of a variable that its owner may bind again stale (specs.py's STALE); arithmetic,
# str() and f-strings read it at its own type, and their operation raises CPython's TypeError. A loop with a yield
# in its body, a yield in one branch, an except handler, str() and f-strings, and a generator
# nested two deep, in a closure of the function, take that path.
from typing import Callable, Iterator


def issue(n: int | None) -> list[int]:
    def gen() -> Iterator[int]:
        for x in [1]:
            if n is not None:
                for y in [1, 2]:
                    yield n + y
    g = gen()
    out = [next(g)]
    n = None
    out.extend(g)
    return out


def in_a_loop(n: int | None) -> list[int]:
    def gen() -> Iterator[int]:
        if n is not None:
            for y in [1, 2, 3]:
                yield n + y
    g = gen()
    out = [next(g), next(g)]
    n = None
    try:
        out.extend(g)
    except TypeError as e:
        out.append(-1)
        print("in_a_loop: TypeError", e)
    return out


def in_one_branch(n: int | None, first: bool) -> list[int]:
    def gen() -> Iterator[int]:
        if n is not None:
            if first:
                yield 0
            yield n + 1
    g = gen()
    out = [next(g)]
    n = None
    try:
        out.extend(g)
    except TypeError as e:
        print("in_one_branch: TypeError", e)
    return out


def in_a_handler(n: int | None) -> list[int]:
    def gen() -> Iterator[int]:
        if n is not None:
            try:
                yield 1
                raise ValueError("v")
            except ValueError:
                yield n + 1
    g = gen()
    out = [next(g)]
    n = None
    try:
        out.extend(g)
    except TypeError as e:
        print("in_a_handler: TypeError", e)
    return out


def formatted(s: str | None) -> list[str]:
    def gen() -> Iterator[str]:
        if s is not None:
            yield "x"
            yield f"{s}!"
            yield str(s)
    g = gen()
    out = [next(g)]
    s = None
    out.extend(g)
    return out


def nested(n: int | None) -> list[int]:
    def mid() -> Callable[[], Iterator[int]]:
        def gen() -> Iterator[int]:
            if n is not None:
                yield 1
                yield n * 2
        return gen
    g = mid()()
    out = [next(g)]
    n = None
    try:
        out.extend(g)
    except TypeError as e:
        print("nested: TypeError", e)
    return out


try:
    print(issue(5))
except TypeError as e:
    print("issue: TypeError", e)
print(in_a_loop(10))
print(in_one_branch(3, True), in_one_branch(3, False))
print(in_a_handler(3))
print(formatted("ab"))
print(nested(4))
