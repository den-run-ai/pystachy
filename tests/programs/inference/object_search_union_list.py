# An object value searched for in a list whose items are a union with a tuple member (in,
# index(), count() and remove()): each item is compared with the value, which is not converted
# to the union, as CPython compares them; this crashed (#2052)
xs: list[int | tuple[int, int]] = [1, (1, 2), 3]
vals: list[object] = [1, (1, 2), 3, 2, (1, 3), "a", 1.0, True, None, (1.0, 2.0), (1, 2, 3)]
for o in vals:
    print(repr(o), o in xs, xs.count(o))
    try:
        print(xs.index(o))
    except ValueError as e:
        print("ValueError", e)
ys: list[str | tuple[int, str] | None] = ["a", (1, "b"), None]
pvals: list[object] = ["a", (1, "b"), None, 1, (1, "c")]
for p in pvals:
    print(repr(p), p in ys, ys.count(p))
zs: list[tuple[int, int] | None] = [(1, 2), None]
q: object = (1, 2)
print(q in zs, zs.index(q))
zs.remove(q)
print(zs)
r: object = 3
xs.remove(r)
print(xs)


def found() -> object:
    return (1, 2)


print(xs.count(found()), xs.index(found()), found() in xs)
d: dict[str, int | tuple[int, int]] = {"a": 1, "b": (1, 2)}
for o in vals:
    print(repr(o), o in d.values())

# An unsuccessful removal must leave the original sequence intact.
missing: object = None
try:
    xs.remove(missing)
except ValueError:
    print("miss", xs)
