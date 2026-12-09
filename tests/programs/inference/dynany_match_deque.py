# pystachy: dynamic-any
# match of an Any subject that holds a collections.deque: a sequence pattern takes it, as
# CPython's deque is a sequence to a pattern (a str or a dict is not), by its length and items
# (#1930: every case fell through to the wildcard)
from collections import deque
from typing import Any


def describe(v: Any) -> str:
    match v:
        case []:
            return "empty"
        case [1, y]:
            return f"1 then {y}"
        case [x, y]:
            return f"pair {x} {y}"
        case [first, *rest] if len(rest) > 2:
            return f"first {first} rest {rest}"
        case [x, *_, 9]:
            return f"from {x} to 9"
        case [*_, last]:
            return f"ends with {last}"
        case other:
            return f"other {other!r}"


def main() -> None:
    values: list[Any] = [deque[int](), deque([5]), deque([1, 2]), deque([7, 8]), deque([1, 2, 3, 4, 5]),
                         deque([2, 3, 9]), deque([4, 5, 6]), deque(["a", "b"]), deque(["s"]),
                         deque([1, 2, 3], maxlen=2), "ab", {"k": 1}, [1, 2], (3, 4, 9), 3, None]
    for v in values:
        print(type(v).__name__, describe(v))
    d: Any = deque([10, 20, 30, 40])
    match d:
        case [a, b, *mid, c]:
            print(a, b, mid, c, type(mid).__name__)
    match d:
        case (p, *q):
            print(p, q, type(q).__name__)
    match d:
        case [*whole]:
            print(whole, type(whole).__name__)
    d.append(50)
    match d:
        case [_, _, _, _, last]:
            print("five, last", last)


main()
