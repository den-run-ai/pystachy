# pystachy: dynamic-any
# x in a class body's Iterable field for an Any x (#2178): the object the field holds is asked
# with what x holds, so a str takes a str and raises CPython's TypeError for any other value, a
# class's __contains__ is called with a value its parameter takes (any other is compared with
# its items, as that __contains__ answers), and a list, a set or a dict compares its items.
from typing import Any, Iterable, Iterator


class Halves:
    def __iter__(self) -> Iterator[float]:
        return iter([0.5, 1.0])

    def __contains__(self, x: float) -> bool:
        return x * 2.0 == float(int(x * 2.0))


class Floats:
    def __init__(self, items: list[float]) -> None:
        self.items = items

    def __iter__(self) -> Iterator[float]:
        return iter(self.items)

    def __contains__(self, x: float) -> bool:
        return x in self.items


class Anything:
    def __iter__(self) -> Iterator[float]:
        return iter([1.0])

    def __contains__(self, x: object) -> bool:
        print("Anything.__contains__", x)
        return False


class Thing:
    pass


class Names:
    names: Iterable[str]

    def __init__(self, names: Iterable[str]) -> None:
        self.names = names


class Box:
    xs: Iterable[float]

    def __init__(self, xs: Iterable[float]) -> None:
        self.xs = xs


def named(x: Any, b: Names) -> bool:
    return x in b.names


def held(x: Any, b: Box) -> bool:
    return x not in b.xs


text = Names("abc")
words = Names(["bc", "x"])
needles: list[Any] = ["bc", "", "q", 1, None, 2.5, [1], (1, 2), {1: 2}, {3}, Thing(), True]
for x in needles:
    try:
        print(named(x, words), named(x, text))
    except TypeError as e:
        print("TypeError:", e)
print(named("x", Names({"x", "y"})), named("z", Names({"x": 1})), named(7, Names(("x", "y"))), named(None, Names({"x"})))
halves = Box(Halves())
print(held(1.5, halves), held(0.25, halves), held(2.0, Box([1.0, 2.0])), held(3.0, Box((1.0, 2.0))))
print(held("s", Box([1.0, 2.0])), held(None, Box([1.0, 2.0])), held(2, Box([1.0, 2.0])), held(True, Box((1.0, 2.0))))
anything = Box(Anything())
for x in needles[5:6] + [0.5, -1.0]:
    print(held(x, anything))
floats = Box(Floats([1.0, 2.5]))
print(held(2.5, floats), held(3.5, floats), held("s", floats), held(None, floats), held([1.0], floats), held(Thing(), floats))
