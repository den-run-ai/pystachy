# A bytes | None and a fixed tuple or None given a default inside a loop, as none_loop_default
# does for a str: a constant's bytes and a constant tuple are not None either. Also a default
# stored into a field, and one that a later iteration keeps.
class Holder:
    def __init__(self, f: str | None) -> None:
        self.f = f


def some_bytes(ps: list[bytes | None]) -> None:
    for x in ps:
        if x is None:
            x = b"a"
        print(x + b"+", len(x))


def pairs(ps: list[tuple[int, str] | None]) -> None:
    for x in ps:
        if x is None:
            x = (7, "d")
        print(x[0] + 1, x[1])
        print(x)


def or_pair(ps: list[tuple[float, str] | None]) -> None:
    for x in ps:
        x = x or (7.5, "d")
        print(x[1], len(x))


def field_default(ps: list[str | None]) -> None:
    for p in ps:
        h = Holder(p)
        v = h.f
        if v is None:
            v = "dflt"
            h.f = v
        x = v
        print(x + "+", h.f is None)


def two_phase(ps: list[str | None]) -> None:
    x: str | None = None
    for p in ps:
        if x is None:
            x = "dflt"
        elif p is not None:
            x = p
        print(x + "+")


def looked_up(ps: list[str | None]) -> None:
    d: dict[int, str | None] = {}
    for i, p in enumerate(ps):
        d[i] = p
    for k in range(len(ps) + 1):
        x = d.get(k)
        if x is None:
            x = "dflt"
        print((x, len(x)))


some_bytes([b"b", None])
pairs([(1, "a"), None])
or_pair([None, (2.5, "b")])
field_default(["b", None])
two_phase([None, "b", None, "c"])
looked_up(["b", None])
