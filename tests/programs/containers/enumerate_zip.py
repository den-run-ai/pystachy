# A for loop over enumerate(zip(...)) and enumerate(zip(...), start) is zip's loop, whose
# rounds enumerate counts: its target takes the count and zip's tuple (mypy's
# 'for position, (type, kind) in enumerate(zip(self.arg_types, self.arg_kinds))')
from collections.abc import Iterator, Sequence
from enum import Enum


class Kind(Enum):
    POS = 0
    STAR = 1


class Formal:
    def __init__(self, pos: int, name: str) -> None:
        self.pos = pos
        self.name = name


class Sig:
    def __init__(self, names: Sequence[str], kinds: list[Kind]) -> None:
        self.names = names
        self.kinds = kinds

    def star(self) -> Formal | None:
        for position, (name, kind) in enumerate(zip(self.names, self.kinds)):
            if kind == Kind.STAR:
                return Formal(position, name)
        return None


def show(f: Formal | None) -> None:
    print(None if f is None else (f.pos, f.name))


show(Sig(["a", "b", "c"], [Kind.POS, Kind.STAR, Kind.POS]).star())
show(Sig(["a"], [Kind.POS]).star())
show(Sig([], []).star())

xs = [10, 20, 30]
ys = ["x", "y"]
for i, (x, y) in enumerate(zip(xs, ys)):
    print(i, x, y)
for i, (x, y) in enumerate(zip(xs, ys), 5):
    print(i, x, y)
for i, (x, y) in enumerate(zip(xs, ys), start=-1):
    print(i, x, y)
for i, pair in enumerate(zip(xs, ys)):
    print(i, pair, pair[0] + 1, pair[1].upper())
for item in enumerate(zip(xs, ys), 1):
    print(item, item[0], item[1][0], item[1][1])
for [i, [x, y]] in enumerate(zip(xs, ys)):
    print(i, x, y)
for i, (x, *rest) in enumerate(zip(xs, xs, xs)):
    print(i, x, rest)
for i, (x,) in enumerate(zip(xs), True):
    print(i, x)
for i, (c, n, f) in enumerate(zip("héy", (1, 2, 3), [0.5, 1.5, 2.5]), 100):
    print(i, c, n, f)
for i, (k, v) in enumerate(zip({"a": 1, "b": 2}, {35, 45} if len(xs) > 9 else {35})):
    print(i, k, v)
# break, continue, else
for i, (x, y) in enumerate(zip(xs, xs)):
    if i == 0:
        continue
    if x == 30:
        break
    print("mid", i, x, y)
else:
    print("no break")
for i, (x, y) in enumerate(zip(xs, ys)):
    pass
else:
    print("else", i, x, y)
nothing: list[int] = []
for i, (x, y) in enumerate(zip(nothing, ys)):
    print("never")
else:
    print("empty")
# the loop sees a list that grows, as zip's iterator does
grow = [1, 2]
other = [7, 8, 9, 10]
for i, (g, o) in enumerate(zip(grow, other)):
    if i < 1:
        grow.append(99)
    print(i, g, o)
# comprehensions and consumers
print([(i, x, y) for i, (x, y) in enumerate(zip(xs, ys))])
print({i: y * x for i, (x, y) in enumerate(zip([1, 2], ys), 1)})
print({(i, y) for i, (x, y) in enumerate(zip(xs, ys))} == {(0, "x"), (1, "y")})
print(sum(i * x for i, (x, y) in enumerate(zip(xs, ys), 1)))
print(list(enumerate(zip(xs, ys))))
print(list(enumerate(zip(xs, ys), 3)))
print([p for p in enumerate(zip(xs, ys))])
print(sorted(enumerate(zip(ys, xs)), reverse=True))
print(dict(enumerate(zip(xs, ys))))
print(max(enumerate(zip(xs, ys))), any(i == 1 for i, _ in enumerate(zip(xs, ys))))
print(", ".join(f"{i}:{x}{y}" for i, (x, y) in enumerate(zip(xs, ys))))


def gen() -> Iterator[tuple[int, tuple[int, str]]]:
    yield from enumerate(zip(xs, ys), 2)


print(list(gen()))
