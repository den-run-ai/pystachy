# x in a class body's Iterable field for an x that is no item (#2178): a str takes the text of a
# StrEnum's member and raises CPython's TypeError for a member of another enum, a function, a
# class, a generator or a tuple; a list compares each with its items.
from enum import Enum, StrEnum
from typing import Callable, Iterable, Iterator, Optional


class Color(StrEnum):
    RED = "bc"
    BLUE = "b"
    GREEN = "zz"


class Kind(str, Enum):
    A = "ab"


class Plain(Enum):
    P = "ab"


class Box:
    names: Iterable[str]

    def __init__(self, names: Iterable[str]) -> None:
        self.names = names


def color(k: int) -> Optional[Color]:
    return None if k == 0 else Color.RED if k == 1 else Color.GREEN


def twice(n: int) -> int:
    return n * 2


def letters() -> Iterator[str]:
    yield "a"


def composed(f: Callable[[int], int]) -> Callable[[int], int]:
    return lambda n: f(f(n))


b = Box("abc")
print(Color.RED in b.names, Color.BLUE in b.names, Color.GREEN in b.names, Color.RED not in b.names)
print(Kind.A in b.names, color(1) in b.names, color(2) in b.names)
words = Box(["bc", "x"])
print(Color.RED in words.names, Color.BLUE in words.names, color(0) in words.names, Plain.P in words.names)
both = composed(twice)
for probe in range(7):
    try:
        if probe == 0:
            print(Plain.P in b.names)
        elif probe == 1:
            print(color(0) in b.names)
        elif probe == 2:
            print(twice in b.names)
        elif probe == 3:
            print(Box not in b.names)
        elif probe == 4:
            print(letters() in b.names)
        elif probe == 5:
            print((1, "a") in b.names)
        else:
            print({"a": 1} in b.names)
    except TypeError as e:
        print(probe, "TypeError:", e)
print(Box in words.names, letters() in words.names, both in words.names, (1, "a") in words.names)
print(twice not in words.names, [n for n in words.names])
