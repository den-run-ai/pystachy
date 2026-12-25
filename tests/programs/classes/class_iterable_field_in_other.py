# x in a stored Iterable whose object's class defines __contains__ (#2178): the method is called
# with an x that its parameter takes, also one that may be None and is not. An x that is None,
# or of another type, is compared with the object's items, which is what a __contains__ that
# agrees with its __iter__ answers, in a class body's field and in a Protocol method's result.
from typing import Iterable, Iterator, Optional, Protocol


class Exact:
    def __init__(self, items: list[str]) -> None:
        self.items = items

    def __iter__(self) -> Iterator[str]:
        return iter(self.items)

    def __contains__(self, x: str) -> bool:
        return x in self.items


class Folded:
    def __init__(self, items: list[str]) -> None:
        self.items = items

    def __iter__(self) -> Iterator[str]:
        return iter(self.items)

    def __contains__(self, x: object) -> bool:
        return isinstance(x, str) and x.lower() in self.items


class Tag:
    pass


class Box:
    names: Iterable[str]

    def __init__(self, names: Iterable[str]) -> None:
        self.names = names


class HasNames(Protocol):
    def names(self) -> Iterable[str]: ...


class Shelf:
    def __init__(self, held: Folded) -> None:
        self.held = held

    def names(self) -> Folded:
        return self.held


class Drawer:
    def names(self) -> list[str]:
        return ["a", "b"]


def word(n: int) -> Optional[str]:
    return None if n == 0 else "a" if n == 1 else "B"


def listed(s: HasNames, x: Optional[str]) -> bool:
    return x in s.names()


def absent(s: HasNames) -> bool:
    return None not in s.names() and 7 not in s.names() and Tag() not in s.names()


for box in [Box(Exact(["a", "b"])), Box(Folded(["a", "b"]))]:
    print(word(0) in box.names, word(1) in box.names, word(2) in box.names, word(0) not in box.names)
    print("a" in box.names, "B" in box.names, None in box.names, 1 in box.names, 2.5 in box.names)
    print(True in box.names, Tag() in box.names, ("a",) in box.names, ["a"] in box.names)
sources: list[HasNames] = [Shelf(Folded(["a", "b"])), Drawer()]
for s in sources:
    print(listed(s, word(0)), listed(s, word(1)), listed(s, word(2)), absent(s))
