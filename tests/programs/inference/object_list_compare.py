# == and != of storage annotated object with typed containers, in either order, in a program where
# no module opts in to dynamic Any: lists of different lengths differ without comparing items,
# others compare item by item, the same object first and then ==, stopping at the first
# difference, as CPython does; lists of numbers, strings, unions and values that may be None, a
# list literal, a mapping and a tuple (docs/dynamic-any.md#object-storage)


class P:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, o: object) -> bool:
        print("P.eq", self.n)
        return isinstance(o, P) and o.n == self.n


def cmp(ys: list[P], xs: list[object]) -> None:
    print(ys == xs, xs == ys, ys != xs)


p = P(1)
cmp([p, P(2)], [p, P(2)])
cmp([P(3), P(4)], [P(5), P(4)])
cmp([], [])
cmp([P(6)], [])
ints = [1, 2, 3]
objs: list[object] = [1, 2.0, 3]
print(ints == objs, objs == ints, ints != objs)
objs2: list[object] = [1, "2", 3]
print(ints == objs2, objs2 != ints)
floats = [1.5, 2.5]
objs5: list[object] = [1.5, 2.5]
print(floats == objs5, objs5 == floats)
mixed = [1, "a", 2.5]
objs6: list[object] = [1, "a", 2.5]
print(mixed == objs6, mixed != objs6, objs6 == mixed, [1, "a", 2.5] == objs6, [1, "a"] != objs6)
opts: list[int | None] = [1, None]
objs3: list[object] = [1, None]
print(opts == objs3, objs3 == opts, objs3 != opts)
strs = ["a", "b"]
objs4: list[object] = ["a", "b"]
print(strs == objs4, objs4 == strs, ["a"] == objs4)
d: dict[str, object] = {"a": 1, "b": "x"}
e = {"a": 1, "b": "x"}
print(e == d, d == e, e != d, {"a": 1, "b": 2} == d)
ts: tuple[object, ...] = (1, "a")
print((1, "a") == ts, ts == (1, "a"), ts != (1, "b"))
