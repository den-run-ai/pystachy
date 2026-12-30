# str.format() of a run-time format string takes a star's items where the star is evaluated, as
# CPython's call extends its list of positional arguments: a later argument that changes the
# container does not change them. A sole star with keywords is taken once the keywords are
# evaluated, as CPython's call takes it then.
from collections.abc import Iterator


def fields(n: int) -> str:
    return " ".join(["{}"] * n)


def grow(xs: list[int], v: int) -> int:
    xs.append(v)
    return v * 3


def counted(n: int) -> Iterator[int]:
    for i in range(n):
        print("yield", i)
        yield i


def note(s: str) -> str:
    print("eval", s)
    return s


def add_key(d: dict[str, int], k: str) -> str:
    d[k] = 0
    return k


xs = [1, 2]
print(fields(3).format(*xs, grow(xs, 3)))
print(xs)
ys = [4]
print(fields(3).format(*ys, *ys, grow(ys, 5)))
zs = [6]
print(fields(3).format(*zs, *[grow(zs, 7)], 8))
print(fields(3).format(*counted(2), note("after")))
d = {"a": 1}
print(fields(2).format(*d, add_key(d, "z")))
t = (1, 2)
print(fields(4).format(*t, *"ab"))
ws = [1]
print("{} {k}".replace("{}", "{} {}").replace("{k}", "{k}").format(*ws, k=grow(ws, 2)))
