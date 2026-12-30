# f(*xs) where only the run time knows xs's length, into a function, method, closure, lambda or
# constructor that takes *args: the items past its positional parameters are a tuple of any
# length. A list, a tuple of any length, a range, a str, a dict (its keys), a set or a generator
# gives the items, and other arguments may come before, between and after the stars


def total(*nums):
    return sum(nums)


def show(label, *items):
    return f"{label}: {len(items)} {items}"


def merge(first, *rest):
    if not rest:
        return [first]
    return [first] + merge(*rest)


def scale(*xs, factor=1):
    return [x * factor for x in xs]


class Logger:
    def __init__(self):
        self.lines = []

    def log(self, *parts):
        self.lines.append(" ".join(str(p) for p in parts))
        return len(parts)


class Vec:
    def __init__(self, *parts):
        self.parts = list(parts)

    def __repr__(self):
        return f"Vec({self.parts})"


def make_adder(k):
    def add(*xs):
        return k + sum(xs)
    return add


values = [3, 5, 7]
print(total(*values))
print(total(*range(1, 11)))
print(total(*tuple(values)))
print(total(*(v * 2 for v in values)))
print(show("data", *values))
print(show("none", *values[:0]))
print(show("chars", *"abc"))
print(show("keys", *{"a": 1, "b": 2}))
print(show("set", *sorted({3, 1, 2})))
print(total(0, *values, 100, *values))
print(merge(*[3, 1, 2][:]))
print(scale(*values, factor=10))
log = Logger()
words = "the quick fox".split()
print(log.log(*words), log.log("x", *words), log.lines)
print(Vec(*[1.5, 2.5]))
print(make_adder(5)(*values))
count = lambda *a: len(a)
print(count(*values), count(*values, *values))
