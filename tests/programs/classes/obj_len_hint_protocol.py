# list(), tuple(), sorted() and list.extend() of a stored Iterable interface value ask its object
# for a length hint after __iter__, as CPython asks any object (#2180): a class's __len__ runs, its
# TypeError means no hint, another exception and a negative length propagate; an object without
# __len__ and a list are iterated as before
from typing import Iterable, Iterator, Protocol

calls: list[str] = []


class HasSpan(Protocol):
    def span(self) -> Iterable[int]: ...


class Sized:
    def __iter__(self) -> Iterator[int]:
        calls.append("iter")
        return iter([3, 1, 2])

    def __len__(self) -> int:
        calls.append("len")
        return 3


class Plain:
    def __iter__(self) -> Iterator[int]:
        calls.append("plain iter")
        return iter([9, 8])


class NoHint(Sized):
    def __len__(self) -> int:
        calls.append("no hint")
        raise TypeError("unsized")


class Negative(Sized):
    def __len__(self) -> int:
        calls.append("negative")
        return -1


class A:
    def span(self) -> Iterable[int]:
        return Sized()


class B:
    def span(self) -> Iterable[int]:
        return Plain()


class C:
    def span(self) -> Iterable[int]:
        return [5, 4]


class D:
    def span(self) -> Iterable[int]:
        return NoHint()


class E:
    def span(self) -> Iterable[int]:
        return Negative()


def run(h: HasSpan) -> None:
    xs: list[int] = [0]
    xs.extend(h.span())
    print(list(h.span()), tuple(h.span()), sorted(h.span()), xs)


def test(h: HasSpan, expect: list[str]) -> None:
    calls.clear()
    run(h)
    assert calls == expect, calls


test(A(), ["iter", "len"] * 4)
test(B(), ["plain iter"] * 4)
test(C(), [])
test(D(), ["iter", "no hint"] * 4)
calls.clear()
try:
    run(E())
except ValueError as e:
    print("ValueError", e)
assert calls == ["iter", "negative"], calls
print("done")
