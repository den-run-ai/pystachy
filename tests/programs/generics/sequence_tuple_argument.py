# A tuple where a parameter is annotated Sequence[T]: the function compiles for the tuple the
# call gives, so its body reads the argument itself, as CPython's does
import collections.abc
import typing
from collections.abc import Sequence
from typing import Optional, Sequence as Seq


def total(xs: Sequence[int]) -> int:
    n = 0
    for x in xs:
        n += x
    return n + len(xs)


def kinds(xs: Sequence[int]) -> str:
    out = type(xs).__name__ + " " + repr(xs) + " " + str(xs == (1, 2)) + " " + str(xs == [1, 2])
    out += " " + str(isinstance(xs, tuple)) + " " + str(2 in xs) + " " + str(xs[-1])
    return out + " " + str(list(reversed(xs))) + " " + str(xs[1:])


def same(xs: Sequence[int], ys: Sequence[int]) -> bool:
    return xs is ys


def named(xs: "Seq[int] | None" = None) -> str:
    if xs is None:
        return "none"
    return str(len(xs)) + str(xs)


def joined(n: int, xs: Optional[typing.Sequence[str]] = None, sep: str = ",") -> str:
    if xs is None:
        xs = ["z"]
    return sep.join(xs) + str(n)


def summed(xs: collections.abc.Sequence[int] = ()) -> int:
    return sum(xs)


def pick(flag: bool) -> tuple[int, ...] | None:
    return tuple([1, 2, 3]) if flag else None


def note(log: list[str], s: str, xs: tuple[int, ...]) -> tuple[int, ...]:
    log.append(s)
    return xs


def both(xs: Sequence[int], ys: Sequence[int]) -> int:
    return len(xs) * 10 + len(ys)


def twice(xs: Sequence[int]) -> tuple[int, ...]:
    return tuple(xs) + tuple(xs)


t = (1, 2)
v = tuple([1, 2])
l = [1, 2]
print(total(l), total(t), total(v), total(()), total((7,)))
print(kinds(t))
print(kinds(v))
print(kinds(l))
print(same(t, t), same(v, v), same(l, l), same(l, [1, 2]))
print(named(), named([1]), named(t), named(v), named(xs=t), named(None), named(pick(True)), named(pick(False)))
print(joined(1), joined(2, ("a", "b")), joined(3, xs=tuple(["c", "d"]), sep="-"), joined(xs=["e"], n=4))
print(summed(), summed(t), summed(v), summed([9]))
log: list[str] = []
print(both(note(log, "a", (1,)), note(log, "b", (1, 2))), both(ys=note(log, "c", (1, 2, 3)), xs=note(log, "d", ())), log)
print(len(twice(twice(twice((1, 2))))), total(twice(twice([1]))), both(twice((1,)), [1]))
