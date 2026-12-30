# An object of a class deriving from set or frozenset passed where set[T] or frozenset[T]
# is annotated keeps its class, and compares with plain sets in both operand orders.
import collections.abc


class Ids(set[int]):
    def biggest(self) -> int:
        return max(self)


class Frozen(frozenset[int]):
    pass


def grow(s: set[int], x: int) -> int:
    s.add(x)
    return len(s)


def show(s: set[int]) -> str:
    return f"{type(s).__name__} {len(s)} {isinstance(s, Ids)}"


def frozen(f: frozenset[int]) -> str:
    return f"{type(f).__name__} {sorted(f)} {hash(f) == hash(frozenset(f))}"


def maybe(s: set[int] | None) -> int:
    return -1 if s is None else len(s)


a = Ids([1, 2])
b = grow(a, 5)
print(b, repr(a), a.biggest(), show(a), show({1}), maybe(a), maybe(None))
f = Frozen([4, 3])
print(frozen(f), frozen(frozenset([1])))
print(a == {1, 2, 5}, {1, 2, 5} == a, a == frozenset([1, 2, 5]), frozenset([1, 2, 5]) == a, a != {1}, {1} != a)
print(a < {1, 2, 5, 6}, {1} < a, a >= {1}, {1, 2, 5, 9} > a, a <= a, f == {3, 4}, f == Frozen([3, 4]), a == Ids([1, 2, 5]))
print(isinstance(a, collections.abc.Set), isinstance(a, collections.abc.MutableSet), isinstance(a, collections.abc.Iterable))
print(isinstance(a, collections.abc.Sized), isinstance(a, collections.abc.Container), isinstance(a, collections.abc.Hashable))
print(isinstance(f, collections.abc.Set), isinstance(f, collections.abc.MutableSet), isinstance(f, collections.abc.Hashable))
try:
    hash(a)
except TypeError as e:
    print("TypeError:", e)
xs = [a, Ids([7])]
print([x.biggest() for x in xs], len(xs[1]))
d: dict[str, Ids] = {"a": a}
d["a"].add(9)
print(repr(a), sorted(d["a"]))
