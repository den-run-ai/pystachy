# Variables, fields, results and items annotated object hold a value of any type in a program
# where no module opts in to dynamic Any. Such a value supports what a type checker allows on
# object: str(), repr(), format(), ==, !=, hash(), truth, isinstance(), type(), callable(),
# hasattr() and 'is' where one side cannot be a number (docs/language/typing.md#object)
from dataclasses import dataclass
from typing import NamedTuple


class Point:
    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y

    def __repr__(self) -> str:
        return f"Point({self.x}, {self.y})"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and self.x == other.x and self.y == other.y

    def __hash__(self) -> int:
        return hash((self.x, self.y))


class Pair(NamedTuple):
    left: int
    right: str


@dataclass
class Slot:
    name: str
    value: object


def pick(n: int) -> object:
    if n == 0:
        return 7
    if n == 1:
        return "seven"
    if n == 2:
        return Point(7, 7)
    if n == 3:
        return None
    return [7, "7"]


items: list[object] = [1, 2.5, "a", None, True, Point(1, 2), (3, 4)]
for it in items:
    print(str(it) == repr(it), f"{it!r:>12}|", bool(it), type(it) is int, callable(it), hasattr(it, "x"))
table: dict[str, object] = {"n": 1, "s": "x"}
table["p"] = Point(0, 0)
print(table, table["p"] == Point(0, 0), table["n"] != 1, hash(table["p"]) == hash(Point(0, 0)))
slots = [Slot("a", 1), Slot("b", "one"), Slot("c", None)]
for s in slots:
    print(s, s.value is None, s.value == 1, s.value is True, hash(s.value) == hash(1))
slots[0].value = Point(5, 5)
print(slots[0], slots[0].value == Point(5, 5))
fn: object = pick
print(callable(fn), callable(items[0]), fn == pick, fn is pick, fn != len)
x: object = 5
print(x, x == 5)
x = "five"
print(x, x == "five", x is None, not x)
for n in range(5):
    v = pick(n)
    print(n, v, isinstance(v, int), isinstance(v, (str, list)), type(v) is Point, v == Point(7, 7), v is None)
pair: object = Pair(1, "a")
print(pair, pair == Pair(1, "a"), pair == (1, "a"), pair != (1, "b"), hash(pair) == hash((1, "a")))
print(f"{pick(0):>4}|{pick(1)!s:<6}|{format(pick(2))}|{pick(3)}")
