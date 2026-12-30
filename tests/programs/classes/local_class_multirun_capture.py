# The methods of a class inside a function that may run more than once read the function's names
# that it binds once before the class statement (a parameter, or one assignment of its own):
# each object takes them where the function or one of its methods makes it, so that every run's
# objects read that run's values, a mutable one the same object, also in __init__ and properties


def apply_all(scale: int, xs: list[int]) -> list[int]:
    class Scaler:
        def apply(self, x: int) -> int:
            return x * scale

    s = Scaler()
    return [s.apply(x) for x in xs]


print(apply_all(2, [1, 2]), apply_all(3, [1]))


class Outer:
    def __init__(self, base: int) -> None:
        self.base = base

    def helper(self, n: int) -> list[int]:
        base = self.base

        class Step:
            def __init__(self, i: int) -> None:
                self.i = i

            def value(self) -> int:
                return base + self.i

        return [Step(i).value() for i in range(n)]


o = Outer(10)
print(o.helper(2), o.helper(3), Outer(1).helper(1))


def build(unit: str, vals: list[float]) -> list[str]:
    class Q:
        def __init__(self, v: float) -> None:
            self.text = f"{v}{unit}"

        def show(self) -> str:
            return self.text + "/" + unit

    return [Q(v).show() for v in vals]


print(build("m", [1.0, 2.5]), build("s", [3.0]))


def tree(fan: int, depth: int) -> int:
    class T:
        def __init__(self, d: int) -> None:
            self.kids = [T(d - 1) for _ in range(fan)] if d > 0 else []

        def size(self) -> int:
            return 1 + sum(k.size() for k in self.kids) + fan * 0

    return T(depth).size()


print(tree(2, 2), tree(3, 1), tree(1, 3))


def collect(n: int) -> list[int]:
    seen: list[int] = []

    class Rec:
        def add(self, v: int) -> None:
            seen.append(v)

    r = Rec()
    for i in range(n):
        r.add(i * i)
    return seen


print(collect(3), collect(1))


def fmt(prefix: str, width: int, items: list[str]) -> list[str]:
    sep = "|"

    class F:
        """Formats one item."""

        def __init__(self, s: str) -> None:
            """Keep it."""
            self.s = s

        def out(self) -> str:
            return prefix + sep + self.s.ljust(width) + sep

        @property
        def size(self) -> int:
            return len(self.out()) - width

    fs = [F(s) for s in items]
    print(fs[0].size)
    return [f.out() for f in fs]


print(fmt("#", 3, ["a", "bb"]), fmt(">", 1, ["c"]))


def make(k, xs: list[int]) -> list[int]:
    class Add:
        def run(self, x: int) -> int:
            return x + k

    return [Add().run(x) for x in xs]


print(make(1, [1, 2]), make(10, [5]))


def check(tag: str) -> str:
    class Tagged:
        def __init__(self, v: int) -> None:
            self.v = v

        def __eq__(self, o: object) -> bool:
            return isinstance(o, Tagged) and o.v == self.v

        def __repr__(self) -> str:
            return f"{tag}({self.v})"

    a = Tagged(1)
    b = Tagged(1)
    return f"{a} {a == b} {a is b} {isinstance(a, Tagged)} {type(a) is Tagged} {[a, Tagged(2)]}"


print(check("x"), check("y"))
