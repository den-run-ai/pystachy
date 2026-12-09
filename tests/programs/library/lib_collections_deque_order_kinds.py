# deque orderings of items of each kind, as a list's: the first pair of items that differ by ==
# is ordered by the operator alone, an object's method reflected where it has no other, with
# CPython's TypeError where neither method takes the other (#1954)
from collections import deque


class OnlyLt:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: object) -> bool:
        print("eq", self.v)
        return isinstance(other, OnlyLt) and self.v == other.v

    def __lt__(self, other: "OnlyLt") -> bool:
        print("lt", self.v)
        return self.v < other.v


class Sub(deque[int]):
    pass


def orders_int(a: deque[int], b: deque[int]) -> None:
    print("int", a < b, a <= b, a > b, a >= b, a == b, a != b)


def orders_str(a: deque[str], b: deque[str]) -> None:
    print("str", a < b, a <= b, a > b, a >= b, a == b, a != b)


def orders_float(a: deque[float], b: deque[float]) -> None:
    print("float", a < b, a <= b, a > b, a >= b, a == b, a != b)


def orders_tuple(a: deque[tuple[int, str]], b: deque[tuple[int, str]]) -> None:
    print("tuple", a < b, a <= b, a > b, a >= b, a == b, a != b)


def orders_nested(a: deque[deque[int]], b: deque[deque[int]]) -> None:
    print("nested", a < b, a <= b, a > b, a >= b, a == b, a != b)


def orders_list(a: deque[list[int]], b: deque[list[int]]) -> None:
    print("list", a < b, a <= b, a > b, a >= b, a == b, a != b)


orders_int(deque([1, 2, 3]), deque([1, 2, 4]))
orders_int(deque([1, 2]), deque([1, 2, 4]))
orders_int(deque([5]), deque([1, 2, 4]))
orders_int(deque[int](), deque[int]())
orders_str(deque(["a", "b"]), deque(["a", "c"]))
orders_float(deque([1.0, float("nan")]), deque([1.0, 2.0]))
orders_float(deque([1.5]), deque([1.5, 0.0]))
orders_tuple(deque([(1, "a"), (2, "b")]), deque([(1, "a"), (2, "c")]))
orders_nested(deque([deque([1]), deque([2, 3])]), deque([deque([1]), deque([2])]))
orders_list(deque([[1, 2]]), deque([[1, 3]]))
s = Sub([1, 2])
t = Sub([1, 3])
print("sub", s < t, s >= t, s == t, s != t)

x = deque([OnlyLt(1), OnlyLt(2)])
y = deque([OnlyLt(1), OnlyLt(3)])
print(x < y)
print(x > y)
for op in ["<=", ">="]:
    try:
        print(x <= y if op == "<=" else x >= y)
    except TypeError as e:
        print("TypeError", e)

o = deque([1, None])
p = deque([1, 2, None])
p.pop()
for op in ["<", "=="]:
    try:
        print(op, o < p if op == "<" else o == p)  # type: ignore[operator]
    except TypeError as e:
        print("TypeError", e)

dd = deque([{"a": 1}])
de = deque([{"a": 2}])
print(dd == de, dd != de)
try:
    print(dd < de)  # type: ignore[operator]
except TypeError as e:
    print("TypeError", e)
