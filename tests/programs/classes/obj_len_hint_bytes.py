# bytes(x) of an object asks it for a length hint after its __iter__, as CPython's
# PyBytes_FromObject does (and list(x)): a class's __len__ runs, its TypeError means no hint,
# another exception and a negative length propagate, and a stored protocol value's object is
# asked too; bytearray(x) asks for none, as in CPython
from collections.abc import Iterator
from typing import Iterable, Protocol

calls: list[str] = []


class Sized:
    def __iter__(self) -> Iterator[int]:
        calls.append("iter")
        return iter([65, 66])

    def __len__(self) -> int:
        calls.append("len")
        return 2


class NoHint(Sized):
    def __len__(self) -> int:
        calls.append("no hint")
        raise TypeError("unsized")


class Negative(Sized):
    def __len__(self) -> int:
        calls.append("negative")
        return -1


class HasSpan(Protocol):
    def span(self) -> Iterable[int]: ...


class Spans:
    def span(self) -> Iterable[int]:
        return Sized()


def check(expect: list[str]) -> None:
    assert calls == expect, calls
    calls.clear()


def show(h: HasSpan) -> None:
    print(bytes(h.span()))


print(bytes(Sized()))
check(["iter", "len"])
print(bytearray(Sized()))
check(["iter"])
print(bytes(NoHint()))
check(["iter", "no hint"])
show(Spans())
check(["iter", "len"])
try:
    print(bytes(Negative()))
except ValueError as e:
    print("ValueError", e)
check(["iter", "negative"])
print("done")
