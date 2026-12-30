# dict() with keyword arguments and a ** of a dict or of **kwargs: CPython evaluates the positional
# argument, then the keywords' values in order (a TypeError for a key that two give, once the
# second is merged), then takes the argument's items and the keywords' after them
log: list[str] = []


def v(tag: str, x: int) -> int:
    log.append(tag)
    return x


def pairs() -> list[tuple[str, int]]:
    log.append("pairs")
    return [("p", 0), ("z", -1)]


d = {"x": 1}
e = {"y": 2}
print(dict(a=1, b=2))
print(dict(d, z=3))
print(dict(**e))
print(dict(d, **e))
print(dict(d, **e, z=3))
print(dict(d, z=3, **e))
print(dict([("a", 1)], b=2))
print(dict(d, x=5))
print(dict(pairs(), z=v("z", 9)), log)
log.clear()
print(dict(z=v("z", 1), **{"w": v("w", 2)}), log)


def kw(**k: int) -> dict[str, int]:
    return dict(d, **k)


print(kw(q=7, r=8))
try:
    print(dict(e, y=v("late", 5), **e))
except TypeError as err:
    print("TypeError", err, log)
try:
    print(dict(**e, y=v("y2", 6)))
except TypeError as err:
    print("TypeError", err, log)
print(dict(a=1, b="x"))


def maybe(flag: bool) -> dict[str, int] | None:
    return {"m": 1} if flag else None


print(dict(**maybe(True)))
try:
    print(dict(d, **maybe(False)))
except TypeError as err:
    print("TypeError", err)
