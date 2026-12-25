# x in a class body's Iterable field that holds a list, tuple, set, frozenset, dict, range or
# generator (#2178): the container's own answer, for an x of any type (a set or dict raises
# CPython's TypeError for a list or a dict, which it cannot hash, and a dict for a set), and a
# generator is consumed up to the first match.
from typing import Iterable, Iterator


class Box:
    xs: Iterable[int]

    def __init__(self, xs: Iterable[int]) -> None:
        self.xs = xs


def numbers() -> Iterator[int]:
    for i in range(5):
        print("yield", i)
        yield i


boxes = [Box([1, 2, 3]), Box((1, 2, 3)), Box({1, 2, 3}), Box(frozenset([1, 2, 3])), Box({1: "a", 2: "b", 3: "c"}), Box(range(1, 4))]
for box in boxes:
    print(2 in box.xs, 7 in box.xs, 2 not in box.xs, 7 not in box.xs)
    print(True in box.xs, 2.0 in box.xs, 2.5 in box.xs, "a" in box.xs, None in box.xs, (2,) in box.xs)
    for probe in range(3):
        try:
            if probe == 0:
                print([2] in box.xs)
            elif probe == 1:
                print({2} in box.xs)
            else:
                print({2: "b"} not in box.xs)
        except TypeError as e:
            print(probe, "TypeError:", e)
print([n for n in range(6) if all(n in box.xs for box in boxes)])
g = Box(numbers())
print(2 in g.xs)
print(list(g.xs))
print(2 in g.xs, 2 not in g.xs)
late = Box(numbers())
print(9 not in late.xs)
print(list(late.xs))
