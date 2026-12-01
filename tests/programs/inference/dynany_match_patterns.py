# pystachy: dynamic-any
# match of an Any subject: sequence patterns take a list, a tuple or a range (not a str or dict)
# by its length, items read by index (after a star, at the length as each is read) and a starred
# capture a new list; dataclass patterns test isinstance() and bind the object's fields as a
# typed subject's; value, singleton and capture patterns as for any value
from dataclasses import dataclass
from typing import Any


@dataclass
class Point:
    x: int
    y: int


@dataclass
class Tagged:
    name: str
    tags: list[str]


def describe(v: Any) -> str:
    match v:
        case []:
            return "empty"
        case [x]:
            return f"one {x}"
        case [1, y]:
            return f"1 then {y}"
        case [x, y]:
            return f"pair {x} {y}"
        case [first, *rest] if len(rest) > 2:
            return f"first {first} rest {rest}"
        case [*_, last]:
            return f"ends with {last}"
        case Point(x=0, y=yy):
            return f"on the y axis at {yy}"
        case Point(a, b):
            return f"point {a} {b}"
        case Tagged(name, tags) if len(tags) > 0:
            tags.append("seen")
            return f"tagged {name} {tags[0]}"
        case Tagged(name=n):
            return f"untagged {n}"
        case "s":
            return "the str s"
        case True:
            return "true"
        case None:
            return "none"
        case 3 | 4:
            return "three or four"
        case other:
            return f"other {other!r}"


def main() -> None:
    t = Tagged("t", ["a"])
    values: list[Any] = [[], [5], [1, 2], (7, 8), [1, 2, 3, 4, 5], (1, 2, 3), range(3), range(10),
                         "ab", "s", {"k": 1}, Point(0, 9), Point(2, 3), t, Tagged("u", []), True, None, 3, 2.5]
    for v in values:
        print(describe(v))
    print(t.tags)
    match values[4]:
        case [a, b, *mid, c]:
            print(a, b, mid, c, type(mid).__name__)
    match values[5]:
        case (p, *q):
            print(p, q, type(q).__name__)


main()
