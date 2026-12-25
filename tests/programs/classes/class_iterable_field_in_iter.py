# x in a class body's Iterable field that holds an object whose class has __iter__ and no
# __contains__ steps through its items (#2178): an item that is x matches before its __eq__ is
# asked, another item by ==, and the first match ends the iteration. A subclass that defines
# __contains__ is asked instead.
from typing import Iterable, Iterator


class Never:
    def __init__(self, name: str) -> None:
        self.name = name

    def __eq__(self, other: object) -> bool:
        print("Never.__eq__", self.name)
        return False


class Same:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, other: object) -> bool:
        print("Same.__eq__", self.n)
        return isinstance(other, Same) and other.n == self.n

    def __hash__(self) -> int:
        return self.n


class Listed:
    def __init__(self, items: list[Never]) -> None:
        self.items = items

    def __iter__(self) -> Iterator[Never]:
        print("Listed.__iter__")
        return iter(self.items)


class Checked(Listed):
    def __contains__(self, x: Never) -> bool:
        print("Checked.__contains__", x.name)
        return x.name == "c"


class Yielded:
    def __init__(self, items: list[Same]) -> None:
        self.items = items

    def __iter__(self) -> Iterator[Same]:
        for s in self.items:
            print("yield", s.n)
            yield s


class Nevers:
    xs: Iterable[Never]

    def __init__(self, xs: Iterable[Never]) -> None:
        self.xs = xs


class Sames:
    xs: Iterable[Same]

    def __init__(self, xs: Iterable[Same]) -> None:
        self.xs = xs


a = Never("a")
b = Never("b")
c = Never("c")
box = Nevers(Listed([a, b]))
print(a in box.xs)
print(b in box.xs)
print(c in box.xs)
print(c not in box.xs)
checked = Nevers(Checked([a, b]))
print(a in checked.xs, c in checked.xs, b not in checked.xs)
print([n.name for n in checked.xs])
sames = Sames(Yielded([Same(1), Same(2), Same(3)]))
print(Same(2) in sames.xs)
print(Same(9) in sames.xs)
print(Same(1) not in sames.xs)
