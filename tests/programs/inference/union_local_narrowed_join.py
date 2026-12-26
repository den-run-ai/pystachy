# An int | float local that takes an int which isinstance() narrowed from another union, and
# is read after the branches join: its tag, which only tests read, proves each read of its
# payload to the typed-IR check.
class Holder:
    def __init__(self, f: int | str) -> None:
        self.f = f


def ident(v: int | str) -> int | str:
    return v


def joined(x: int | str) -> None:
    y: int | float = 0.5
    if isinstance(x, int):
        y = x
    print(y)


def returned(x: int | str) -> str:
    y: int | float = 0.5
    if isinstance(x, int):
        y = x
    return str(y)


def arithmetic(x: int | str) -> float:
    y: int | float = 0.5
    if isinstance(x, int):
        y = x
    return y * 2.0


def wider(x: int | float | str) -> None:
    y: int | float = 0.5
    if isinstance(x, int):
        y = x
    print(y)


def other_member(x: float | int) -> None:
    y: float | int = 4
    if isinstance(x, float):
        y = x
    print(y)


def field(h: Holder, c: bool) -> None:
    x = h.f
    if isinstance(x, int):
        y: int | float = 0.5
        if c:
            y = x
        print(y)
    else:
        print("other")


def looked_up(d: dict[str, int | str]) -> None:
    x = d["k"]
    y: int | float = 1.5
    if isinstance(x, int):
        y = x
    print(y, isinstance(y, int))


def in_loop(xs: list[float | int]) -> None:
    i = 0
    cur: float | int = 1.5
    while i < len(xs):
        nxt = xs[i]
        if isinstance(nxt, float) and isinstance(cur, float):
            cur = nxt
        elif isinstance(nxt, int):
            cur = nxt
        i += 1
        print(cur)


def for_loop(xs: list[int | str]) -> None:
    y: int | float = 0.25
    for x in xs:
        if isinstance(x, int):
            y = x
        print(y)


joined(3)
joined("s")
print(returned(3), returned("s"))
print(arithmetic(3), arithmetic("s"))
wider(3)
wider(2.5)
wider("s")
other_member(2.5)
other_member(3)
field(Holder(3), True)
field(Holder(3), False)
field(Holder("s"), True)
looked_up({"k": 7})
looked_up({"k": "s"})
in_loop([1.5, 4, 2.5, 3])
for_loop(["a", 3, "b", 4])
print(ident(3), ident("s"))
