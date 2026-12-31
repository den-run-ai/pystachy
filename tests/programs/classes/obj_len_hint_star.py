# A list or tuple display's *x asks x for a length hint after its __iter__, as CPython's
# LIST_EXTEND does (and list(x)): a class's __len__ runs, its TypeError means no hint, another
# exception and a negative length propagate; a stored protocol value's object is asked too.
# Unpacking into a starred target does not ask
from collections.abc import Iterator
from typing import Iterable, Protocol

calls: list[str] = []


class Sized:
    def __init__(self, tag: str) -> None:
        self.tag = tag

    def __iter__(self) -> Iterator[int]:
        calls.append("iter " + self.tag)
        return iter([1, 2])

    def __len__(self) -> int:
        calls.append("len " + self.tag)
        return 2


class NoHint(Sized):
    def __len__(self) -> int:
        calls.append("no hint " + self.tag)
        raise TypeError("unsized")


class Negative(Sized):
    def __len__(self) -> int:
        calls.append("negative " + self.tag)
        return -1


class HasSpan(Protocol):
    def span(self) -> Iterable[int]: ...


class Lazy:
    def __iter__(self) -> Iterator[int]:
        calls.append("lazy body")
        yield 7

    def __len__(self) -> int:
        calls.append("lazy len")
        return 1


class Spans:
    def span(self) -> Iterable[int]:
        return Sized("p")


class LazySpans:
    def span(self) -> Iterable[int]:
        return Lazy()


def check(expect: list[str]) -> None:
    assert calls == expect, calls
    calls.clear()


def show(h: HasSpan) -> None:
    print([*h.span()])


print([*Sized("a")])
check(["iter a", "len a"])
print((*Sized("b"),))
check(["iter b", "len b"])
print([0, *Sized("c"), 9, *NoHint("d")])
check(["iter c", "len c", "iter d", "no hint d"])
show(Spans())
check(["iter p", "len p"])
show(LazySpans())
check(["lazy len", "lazy body"])
print([*Lazy()])
check(["lazy len", "lazy body"])
x, *y = Sized("u")
print(x, y)
check(["iter u"])
try:
    print([*Negative("n")])
except ValueError as e:
    print("ValueError", e)
check(["iter n", "negative n"])
print("done")
