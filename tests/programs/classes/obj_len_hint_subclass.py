# The length hint that list(), sorted(), list.extend(), bytes() and a display's * ask for comes
# from the object's class: a subclass's __len__ runs where the value's static class has none,
# as in CPython, and an object of a class without one is not asked
from collections.abc import Iterator

calls: list[str] = []


class Base:
    def __iter__(self) -> Iterator[int]:
        calls.append("iter")
        return iter([65, 66])


class Sub(Base):
    def __len__(self) -> int:
        calls.append("sub len")
        return 2


class Deeper(Sub):
    pass


class NoHint(Base):
    def __len__(self) -> int:
        calls.append("no hint")
        raise TypeError("unsized")


def make(k: int) -> Base:
    return Sub() if k == 1 else Deeper() if k == 2 else NoHint() if k == 3 else Base()


def check(expect: list[str]) -> None:
    assert calls == expect, calls
    calls.clear()


print(list(make(1)), (*make(2),), sorted(make(3)), list(make(0)))
check(["iter", "sub len", "iter", "sub len", "iter", "no hint", "iter"])
xs = [0]
xs.extend(make(1))
print(xs, bytes(make(2)), [*make(1)], [*make(0)])
check(["iter", "sub len", "iter", "sub len", "iter", "sub len", "iter"])
print("done")
