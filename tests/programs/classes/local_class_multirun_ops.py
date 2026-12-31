# Operations on objects of a local class of a function that may run more than once, which keep
# them in that run: equality and hashing in sets and dicts, by identity too, with statements,
# iteration through a generator method, generator expressions, properties, static and class
# methods, @total_ordering, formatting and operators, and a method that writes a module object.
from functools import total_ordering


def distinct(words: list[str]) -> int:
    class W:
        def __init__(self, w: str) -> None:
            self.w = w.lower()

        def __eq__(self, other: object) -> bool:
            return isinstance(other, W) and other.w == self.w

        def __hash__(self) -> int:
            return hash(self.w)

    s = {W(w) for w in words}
    d = {W(w): i for i, w in enumerate(words)}
    return len(s) * 10 + len(d)


def visit(n: int) -> int:
    class Obj:
        pass

    objs = [Obj() for _ in range(n)]
    seen = {o: True for o in objs}
    seen[objs[0]] = False
    return len(seen) + sum(1 for o in objs if seen[o])


def run(tag: str) -> list[str]:
    log: list[str] = []

    class Ctx:
        def __init__(self, out: list[str]) -> None:
            self.out = out

        def __enter__(self) -> "Ctx":
            self.out.append("enter")
            return self

        def __exit__(self, t, v, tb) -> bool:
            self.out.append("exit")
            return False

    with Ctx(log) as c:
        log.append(tag + str(c is not None))
    return log


def total(xs: list[int]) -> int:
    class Bag:
        def __init__(self, items: list[int]) -> None:
            self.items = items

        def __iter__(self):
            for x in self.items:
                yield x * 2

        def __len__(self) -> int:
            return len(self.items)

        def __contains__(self, x: int) -> bool:
            return x in self.items

    b = Bag(xs)
    print(len(b), 1 in b, list(b))
    return sum(x for x in b) + sum(b)


def size(n: int) -> int:
    class T:
        def __init__(self, k: int) -> None:
            self.kids: list[T] = [T(k - 1) for _ in range(2)] if k > 0 else []

        def size(self) -> int:
            return 1 + sum(c.size() for c in self.kids)

        def leafy(self) -> bool:
            return all(len(c.kids) == 0 for c in self.kids) and any(True for c in self.kids)

    t = T(n)
    print(t.leafy(), T(1).leafy())
    return t.size()


def describe(w: float, h: float) -> str:
    class Rect:
        unit = "cm"

        def __init__(self, w: float, h: float) -> None:
            self.w = w
            self.h = h

        @property
        def area(self) -> float:
            return self.w * self.h

        @staticmethod
        def square(s: float) -> "Rect":
            return Rect(s, s)

        @classmethod
        def unitless(cls, w: float) -> "Rect":
            return cls(w, 1.0)

        def __str__(self) -> str:
            return f"{self.w}x{self.h}{self.unit}"

    r = Rect(w, h)
    return f"{r} {r.area} {Rect.square(2.0).area} {Rect.unitless(3.0)} {Rect.unit}"


def order(xs: list[int]) -> list[int]:
    @total_ordering
    class V:
        def __init__(self, v: int) -> None:
            self.v = v

        def __eq__(self, o: object) -> bool:
            return isinstance(o, V) and self.v == o.v

        def __lt__(self, o: "V") -> bool:
            return self.v < o.v

    vs = [V(x) for x in xs]
    print(vs[0] >= vs[-1], max(vs).v)
    return [v.v for v in sorted(vs, reverse=True)]


def fmt(v: int) -> str:
    class Money:
        def __init__(self, c: int) -> None:
            self.c = c

        def __format__(self, spec: str) -> str:
            return f"${self.c / 100:{spec}}"

        def __add__(self, o: "Money") -> "Money":
            return Money(self.c + o.c)

        def __bool__(self) -> bool:
            return self.c != 0

    m = Money(v) + Money(50)
    return f"{m:.2f} {bool(Money(0))} {bool(m)}"


class Logger:
    def __init__(self) -> None:
        self.lines: list[str] = []


LOG = Logger()


def work(n: int) -> int:
    class Task:
        def __init__(self, i: int) -> None:
            self.i = i

        def run(self) -> int:
            LOG.lines.append(f"task {self.i}")
            return self.i * 2

    return sum(Task(i).run() for i in range(n))


print(distinct(["a", "A", "b"]), distinct(["x"]))
print(visit(3), visit(1))
print(run("a"), run("b"))
print(total([1, 2]), total([5]))
print(size(1), size(2))
print(describe(1.0, 2.0), describe(2.0, 2.0))
print(order([2, 9, 4]), order([1]))
print(fmt(100), fmt(0))
print(work(2), work(3), LOG.lines)
