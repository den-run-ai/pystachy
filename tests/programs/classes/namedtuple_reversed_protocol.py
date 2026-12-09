# reversed() of a NamedTuple follows its class: __reversed__ where it defines one, else CPython's
# sequence protocol, as tuple has no __reversed__: __len__ once, then the fields from n - 1 down;
# past the fields, the first IndexError ends it with none, and a negative __len__ raises
# ValueError (#1949: the fields came all, from the last, whatever the class defined)
from typing import Iterator, NamedTuple


class Row(NamedTuple):
    a: int
    b: int
    c: int

    def __len__(self) -> int:
        print("len of", self.a)
        return self.a


class Short(NamedTuple):
    a: int
    b: int
    c: int

    def __len__(self) -> int:
        return 2


class Back(NamedTuple):
    a: int
    b: int

    def __reversed__(self) -> Iterator[int]:
        return iter([self.b * 100, self.a * 100])


class Gen(NamedTuple):
    a: int
    b: int

    def __reversed__(self) -> Iterator[int]:
        yield self.b + 10
        yield self.a + 10


class Plain(NamedTuple):
    a: int
    b: int


def rev(r: Row | None) -> None:
    try:
        print([v for v in reversed(r)])
    except (ValueError, TypeError) as e:
        print(type(e).__name__, e)


for k in [-1, 0, 2, 3, 5]:
    rev(Row(k, 7, 8))
rev(None)
r = Row(2, 5, 6)
for x in reversed(r):
    print("item", x)
print(sum(reversed(r)), max(reversed(r)))
s = Short(4, 5, 6)
print(sorted(reversed(s)), tuple(reversed(s)), list(reversed(s)), len(s))
print(list(reversed(Back(1, 2))), list(reversed(Gen(1, 2))), list(reversed(Plain(1, 2))))
for x in reversed(Gen(3, 4)):
    print("gen", x)
