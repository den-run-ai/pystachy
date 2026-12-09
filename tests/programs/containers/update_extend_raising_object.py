# list.extend(), set.update() and set.difference_update() of an object take each item its
# iterator gives as it comes, as CPython's do: those before a raise stay (#1841); so does extend()
# of a list of None so far, by an object or a generator
from typing import Iterator


class It:
    # an iterator object that gives 10 and 20, then raises
    def __init__(self, log: list[str]) -> None:
        self.n = 0
        self.log = log

    def __iter__(self) -> "It":
        self.log.append("iter")
        return self

    def __next__(self) -> int:
        self.n += 1
        self.log.append(f"next {self.n}")
        if self.n <= 2:
            return self.n * 10
        raise KeyError("k")


class Sized:
    # an iterable whose iterator is another object, with a length hint
    def __init__(self, log: list[str], bad: str) -> None:
        self.log = log
        self.bad = bad

    def __iter__(self) -> It:
        self.log.append("Sized.iter")
        return It(self.log)

    def __len__(self) -> int:
        self.log.append("len")
        if self.bad == "type":
            raise TypeError("no size")
        if self.bad == "value":
            raise ValueError("bad size")
        return 2


class Yields:
    # an __iter__ that yields 10 and 20, then raises
    def __iter__(self) -> Iterator[int]:
        yield 10
        yield 20
        raise KeyError("k")


class Words:
    # fresh strs, then a raise
    def __init__(self) -> None:
        self.n = 0

    def __iter__(self) -> "Words":
        return self

    def __next__(self) -> str:
        self.n += 1
        if self.n <= 3:
            return "w" + str(self.n) * self.n
        raise KeyError("k")


class Watch:
    # an iterator that sees the list it extends grow
    def __init__(self, xs: list[int]) -> None:
        self.xs = xs
        self.seen: list[int] = []

    def __iter__(self) -> "Watch":
        return self

    def __next__(self) -> int:
        self.seen.append(len(self.xs))
        if len(self.seen) > 3:
            raise StopIteration
        return len(self.seen)


def letters() -> Iterator[str]:
    yield "a"
    yield "b"
    raise KeyError("k")


log: list[str] = []
xs: list[int] = [1]
try:
    xs.extend(It(log))
except KeyError:
    print("KeyError")
print("extend", xs, log)

for bad in ["", "type", "value"]:
    log = []
    xs = [1]
    try:
        xs.extend(Sized(log, bad))
    except KeyError:
        print("KeyError")
    except ValueError as e:
        print("ValueError", e)
    print("sized", repr(bad), xs, log)

xs = [1]
try:
    xs.extend(Yields())
except KeyError:
    print("KeyError")
print("yields", xs)

maybe: It | None = It([])
xs = [1]
try:
    xs.extend(maybe)
except KeyError:
    print("KeyError")
print("optional", xs)

ws: list[str] = ["w"]
try:
    ws.extend(Words())
except KeyError:
    print("KeyError")
print("strs", ws)

xs = [1, 2]
w = Watch(xs)
xs.extend(w)
print("watch", xs, w.seen)

log = []
s: set[int] = {1}
try:
    s.update(It(log))
except KeyError:
    print("KeyError")
print("update", sorted(s), log)

s = {1}
try:
    s.update(Yields())
except KeyError:
    print("KeyError")
print("update yields", sorted(s))

s = {1}
try:
    s.update(It([]), [99])
except KeyError:
    print("KeyError")
print("update first of two", sorted(s))

s = {1}
try:
    s.update([5], It([]))
except KeyError:
    print("KeyError")
print("update second of two", sorted(s))

t: set[int] = {10, 20, 30}
try:
    t.difference_update(It([]))
except KeyError:
    print("KeyError")
print("difference_update", sorted(t))

t = {10, 20, 30}
try:
    t.difference_update(Yields())
except KeyError:
    print("KeyError")
print("difference_update yields", sorted(t))

u: set[int] = {10, 20, 30}
try:
    u.intersection_update(It([]))
except KeyError:
    print("KeyError")
print("intersection_update", sorted(u))

v: set[int] = {10, 30}
try:
    v.symmetric_difference_update(It([]))
except KeyError:
    print("KeyError")
print("symmetric_difference_update", sorted(v))

ys = []
try:
    ys.extend(It([]))
except KeyError:
    print("KeyError")
print("inferred extend", ys)

ys2 = []
try:
    ys2.extend(Yields())
except KeyError:
    print("KeyError")
print("inferred extend yields", ys2)

zs = set()
try:
    zs.update(It([]))
except KeyError:
    print("KeyError")
print("inferred update", sorted(zs))

zs2 = set()
try:
    zs2.update(Words())
except KeyError:
    print("KeyError")
print("inferred update strs", sorted(zs2))

ns = [None]
try:
    ns.extend(Words())
except KeyError:
    print("KeyError")
print("none-filled extend", ns)

ns2 = [None, None]
try:
    ns2.extend(letters())
except KeyError:
    print("KeyError")
print("none-filled extend gen", ns2)
