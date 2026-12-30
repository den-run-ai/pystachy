# What a closure's test narrows of a variable of the function around it holds across a yield
# where that function never binds the variable again once the closure exists (#2276): a
# parameter, and a local bound once before the def. Where it does bind it again, a read after
# the yield is of the variable's own type: it still compiles where only the narrowed type fits
# (an argument of a str parameter, which is tested again), where a test made after the yield
# narrows it again, and where a local copies it. A closure nested two deep reads the new value
# of the outermost function's variable. (No try statement here: in a program with one, the
# typed-IR check loses the test of a variable kept across a yield, #2277.)
from typing import Callable, Iterator


def take(s: str) -> int:
    return len(s)


def parameter(n: int | None) -> list[int]:
    def gen() -> Iterator[int]:
        if n is not None:
            for y in [1, 2]:
                yield n + y
    return list(gen())


def bound_once(s: str | None) -> list[int]:
    k = s

    def gen() -> Iterator[int]:
        if k is not None:
            yield 0
            yield len(k)
    return list(gen())


def typed_argument(s: str | None) -> list[int]:
    def gen() -> Iterator[int]:
        if s is not None:
            yield 0
            yield take(s)
    g = gen()
    out = [next(g)]
    s = "four"
    out.extend(g)
    return out


def tested_again(s: str | None) -> list[int]:
    def gen() -> Iterator[int]:
        if s is not None:
            yield 0
            if s is not None:
                yield len(s) + take(s)
            else:
                yield -1
    g = gen()
    out = [next(g)]
    s = None
    out.extend(g)
    return out


def copied(s: str | None) -> list[str]:
    def gen() -> Iterator[str]:
        if s is not None:
            yield "0"
            t = s
            yield t + "!"
    g = gen()
    out = [next(g)]
    s = "later"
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
    n = 7
    out.extend(g)
    return out


print(parameter(5), parameter(None), bound_once("abc"), bound_once(None))
print(typed_argument("ab"), tested_again("ab"), copied("ab"))
print(nested(4))
