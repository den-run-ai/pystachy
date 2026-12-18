# enumerate(zip(...), start) in a for loop keeps CPython's order: zip() makes its iterators,
# then start is evaluated and its index taken; each round takes zip's items in turn until the
# first iterator ends, and assigns the count before them. A generator the loop made is closed
# where the loop is left
from collections.abc import Iterator


def note(tag: str, xs: list[int]) -> list[int]:
    print("eval", tag)
    return xs


def start(n: int) -> int:
    print("start", n)
    return n


class Count:
    def __init__(self, tag: str, n: int) -> None:
        self.tag = tag
        self.n = n
        self.i = 0

    def __iter__(self) -> "Count":
        print("iter", self.tag)
        return self

    def __next__(self) -> int:
        print("next", self.tag, self.i)
        if self.i >= self.n:
            raise StopIteration
        self.i += 1
        return self.i


class Idx:
    def __index__(self) -> int:
        print("index")
        return 40


# zip() makes its iterators before enumerate's start is evaluated, and start's index is taken once
for i, (a, b) in enumerate(zip(note("a", [1, 2]), Count("c", 3)), start(7)):
    print(i, a, b)
for i, (a, b) in enumerate(zip(Count("d", 1), Count("e", 5)), Idx()):
    print(i, a, b)
# the first exhausted iterator ends it: the ones before it have given one more item
c1 = Count("f", 3)
c2 = Count("g", 1)
for i, (a, b) in enumerate(zip(c1, c2)):
    print(i, a, b)
print(c1.i, c2.i)


def gen(tag: str, n: int) -> Iterator[int]:
    try:
        for k in range(n):
            print("yield", tag, k)
            yield k
    finally:
        print("closed", tag)


for i, (a, b) in enumerate(zip(gen("p", 3), gen("q", 2)), 1):
    print(i, a, b)
for i, (a, b) in enumerate(zip(gen("r", 3), gen("s", 3)), start(2)):
    print(i, a, b)
    if i == 3:
        break
print("after")


def first(xs: list[int], ys: list[str]) -> tuple[int, int, str]:
    for i, (x, y) in enumerate(zip(xs, ys), 1):
        if x > 1:
            return i, x, y
    return -1, -1, ""


print(first([1, 2, 3], ["a", "b", "c"]), first([1], ["a"]))


# a dict whose size changes after zip() made its iterator: before start is evaluated, and in the loop
def add(d: dict[str, int]) -> int:
    d["new"] = 0
    return 0


d1 = {"a": 1}
try:
    for i, (k,) in enumerate(zip(d1), add(d1)):
        print(i, k)
except RuntimeError as ex:
    print("RuntimeError", ex)
d2 = {"a": 1, "b": 2}
try:
    for i, (k, n) in enumerate(zip(d2, [1, 2, 3])):
        print(i, k, n)
        d2["c" + k] = 3
except RuntimeError as ex:
    print("RuntimeError", ex)


# None where an iterable is expected raises before start is evaluated
def maybe(flag: bool) -> list[int] | None:
    return [1] if flag else None


try:
    for i, (a, b) in enumerate(zip([1, 2], maybe(False)), start(9)):
        print(i, a, b)
except TypeError as ex:
    print("TypeError", ex)


class Box:
    def __init__(self) -> None:
        self.i = -1
        self.items: list[int] = [0, 0]


# the count is assigned first, then zip's items in order
box = Box()
for box.i, (box.items[0], box.items[1]) in enumerate(zip([1, 2], [3, 4]), 10):
    print(box.i, box.items)
# nested loops, and names that the loop rebinds
for i, (x, y) in enumerate(zip([1, 2], "ab")):
    for j, (p, q) in enumerate(zip("cd", [x, x]), i):
        print(i, x, y, j, p, q)
i = 5
for i, (i2, i3) in enumerate(zip([i, i + 1], [i * 2, i * 3]), i):
    print(i, i2, i3)
print(i)
