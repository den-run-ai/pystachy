# Inherited methods must win over __getattr__. An unrelated method still
# performs its lookup when saved and never called, including on a container.
from typing import Callable, NamedTuple, Protocol


class P(Protocol):
    def f(self) -> bool: ...
    def __bool__(self) -> bool: ...


class Append(Protocol):
    def append(self, value: int, /) -> None: ...


class Pair(NamedTuple):
    x: int
    y: int


class Record(Protocol):
    def _asdict(self) -> dict[str, int]: ...
    def count(self, value: int, /) -> int: ...


def methods(p: Record) -> None:
    asdict = p._asdict
    count = p.count
    print(asdict(), count(2))


def no() -> bool:
    return False


class L(list[int]):
    def __getattr__(self, name: str) -> Callable[[], bool]:
        print("list hook", name)
        return no


class D(dict[int, int]):
    def __getattr__(self, name: str) -> Callable[[], bool]:
        print("dict hook", name)
        return no


class Missing(list[int]):
    pass


def read(p: P) -> None:
    try:
        saved = p.f
        print("read")
    except AttributeError as e:
        print(e)


def truth(p: P) -> None:
    try:
        unused = p.__bool__
        saved = p.__bool__
        print(saved(), p.__bool__(), bool(p))
    except AttributeError as e:
        print(e)


def inherited(p: Append) -> None:
    saved = p.append
    saved(7)


lst = L([1])
dct = D({1: 2})
read(lst)
read(dct)
read(Missing([1]))
pair = Pair(1, 2)
read(pair)
methods(pair)
truth(lst)
truth(dct)
truth(Missing([1]))
inherited(lst)
print(lst)
