# A class statement inside a function that runs more than once makes a new class each time in
# CPython. Where no object of one run's class leaves that run (each function here returns plain
# values), nothing can tell those classes apart, and one class serves every run: helper classes
# that compute a result, also deriving from each other, dispatching, sorted by __lt__, held in a
# dict, inside a method, and their names (F.<locals>.C).
def depth(n: int) -> int:
    class Node:
        def __init__(self) -> None:
            self.kids: list[Node] = []

        def depth(self) -> int:
            return 1 + max([k.depth() for k in self.kids], default=0)

    root = Node()
    cur = root
    for _ in range(n):
        nxt = Node()
        cur.kids.append(nxt)
        cur = nxt
    return root.depth()


def scaled(xs: list[int]) -> list[int]:
    class Item:
        def __init__(self, v: int) -> None:
            self.v = v * 10

    items = [Item(x) for x in xs]
    return [x.v for x in items]


def ranks(words: list[str]) -> list[str]:
    class Key:
        def __init__(self, w: str) -> None:
            self.w = w

        def __lt__(self, other: "Key") -> bool:
            return (len(self.w), self.w) < (len(other.w), other.w)

        def __repr__(self) -> str:
            return f"Key({self.w!r})"

    keys = sorted([Key(w) for w in words])
    print(keys[0], min(keys), max(keys), keys)
    return [k.w for k in keys]


def buckets(pairs: list[tuple[str, int]]) -> dict[str, list[int]]:
    class Bucket:
        def __init__(self) -> None:
            self.items: list[int] = []

        def add(self, v: int) -> None:
            self.items.append(v)

    bs: dict[str, Bucket] = {}
    for k, v in pairs:
        if k not in bs:
            bs[k] = Bucket()
        bs[k].add(v)
    return {k: b.items for k, b in bs.items()}


def area(n: int) -> float:
    class Shape:
        def area(self) -> float:
            return 0.0

    class Sq(Shape):
        def __init__(self, s: float) -> None:
            self.s = s

        def area(self) -> float:
            return self.s * self.s

    class Circle(Shape):
        def __init__(self, r: float) -> None:
            self.r = r

        def area(self) -> float:
            return 3.0 * self.r * self.r

    shapes: list[Shape] = [Sq(2.0), Circle(1.0), Shape()]
    total = 0.0
    for s in shapes[:n]:
        total += s.area()
    print([type(s).__name__ for s in shapes], isinstance(shapes[0], Shape), isinstance(shapes[2], Sq), type(shapes[1]) is Circle)
    return total


def names(k: int) -> str:
    class Inner:
        pass

    x = Inner()
    return f"{type(x).__name__} {type(x).__qualname__} {Inner.__name__} {Inner.__qualname__} {Inner.__module__} {type(x) is Inner} {k}"


class Report:
    def __init__(self, rows: list[int]) -> None:
        self.rows = rows

    def summary(self) -> str:
        class Acc:
            def __init__(self) -> None:
                self.n = 0
                self.total = 0

            def add(self, v: int) -> None:
                self.n += 1
                self.total += v

        a = Acc()
        for r in self.rows:
            a.add(r)
        return f"{a.n}:{a.total} {type(a).__qualname__}"


print(depth(2), depth(4), depth(0))
print(scaled([1, 2]), scaled([3]))
print(ranks(["ccc", "a", "bb"]), ranks(["zz", "y"]))
print(buckets([("a", 1), ("b", 2), ("a", 3)]), buckets([("x", 0)]))
print(area(2), area(3))
print(names(1))
print(names(2))
print(Report([1, 2]).summary(), Report([5]).summary())
for i in range(3):
    print(depth(i), scaled([i]))
