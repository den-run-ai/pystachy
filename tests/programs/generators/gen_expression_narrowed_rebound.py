# A stored generator expression reads a parameter that a test of its function narrowed where the
# expression is written, and that the function binds again before the generator reads it, when
# the generator runs: an optional's None test, a union's or a class's isinstance(). Each read
# tests the parameter again or, where its own type gives CPython's result, reads it at that
# type: an optional's arithmetic raises CPython's TypeError for None, and a field that the class
# and its subclass both have is read from either (#2269: each read the value from where the
# expression is written; a local's form is gen_expression_narrowed_local.py).
class Base:
    def __init__(self, v: int) -> None:
        self.v = v


class Derived(Base):
    def extra(self) -> int:
        return self.v * 10


def double(a: int) -> int:
    return a * 2


def optional_same(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (x + n for x in [1, 2, 3])
    n = 7
    return list(g)


def optional_none(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (x + n for x in [1, 2, 3])
    n = None
    try:
        return list(g)
    except TypeError as e:
        print("TypeError", e)
        return []


def optional_before(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (double(n) + x for x in [1, 2, 3])
    r = list(g)
    n = None
    return r


def optional_call(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (double(n) + x for x in [1, 2, 3])
    n = 4
    return list(g)


def union_isinstance(n: int | str) -> list[int]:
    if isinstance(n, str):
        return []
    g = (x * n for x in [1, 2])
    n = 3
    return list(g)


def union_text(n: int | str) -> list[str]:
    if isinstance(n, str):
        return []
    g = (f"{n}{x}" for x in [1, 2])
    n = "s"
    return list(g)


def subclass(b: Base) -> list[int]:
    if not isinstance(b, Derived):
        return []
    g = (b.extra() + x for x in [1, 2])
    b = Derived(5)
    return list(g)


def subclass_field(b: Base) -> list[int]:
    if not isinstance(b, Derived):
        return []
    g = (b.v + x for x in [1, 2])
    b = Base(9)
    return list(g)


def between(n: int | None) -> list[int]:
    if n is None:
        return []
    g = (x + n for x in [1, 2, 3])
    a = next(g)
    n = 20
    return [a] + list(g)


print(optional_same(5))
print(optional_none(5))
print(optional_before(5))
print(optional_call(5))
print(union_isinstance(2))
print(union_text(2))
print(subclass(Derived(1)))
print(subclass_field(Derived(1)))
print(between(5))
