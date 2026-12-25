# x in a class body's Iterable[str] field asks the object it holds (#2178): a str answers with
# its substring test, and raises CPython's TypeError for an x that is no str; a list of strs
# compares its items.
from typing import Iterable, Optional


class Tag:
    pass


class Marked(Tag):
    pass


class Box:
    names: Iterable[str]

    def __init__(self, names: Iterable[str]) -> None:
        self.names = names


def text(given: bool) -> Optional[str]:
    return "bc" if given else None


def count(given: bool) -> Optional[int]:
    return 7 if given else None


def tag(kind: int) -> Optional[Tag]:
    return None if kind == 0 else Tag() if kind == 1 else Marked()


b = Box("abc")
print("bc" in b.names, "b" in b.names, "" in b.names, "abc" in b.names)
print("abcd" in b.names, "ca" in b.names, "B" in b.names)
print("bc" not in b.names, "b" not in b.names, "cb" not in b.names)
print(text(True) in b.names, text(True) not in b.names)
for probe in range(11):
    try:
        if probe == 0:
            print(text(False) in b.names)
        elif probe == 1:
            print(1 in b.names)
        elif probe == 2:
            print(None in b.names)
        elif probe == 3:
            print(1.5 not in b.names)
        elif probe == 4:
            print(True in b.names)
        elif probe == 5:
            print(count(True) in b.names)
        elif probe == 6:
            print(count(False) not in b.names)
        elif probe == 7:
            print(tag(0) in b.names)
        elif probe == 8:
            print(tag(1) in b.names)
        elif probe == 9:
            print(tag(2) in b.names)
        else:
            print(["b"] in b.names)
    except TypeError as e:
        print(probe, "TypeError:", e)
words = Box(["abc", "b"])
print("bc" in words.names, "b" in words.names, "abc" not in words.names)
print(1 in words.names, None in words.names, text(True) in words.names, count(True) in words.names, tag(2) in words.names)
print([n for n in ["a", "ab", "ba", "c"] if n in b.names and n not in words.names])
