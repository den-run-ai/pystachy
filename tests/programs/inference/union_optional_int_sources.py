# The int of an int | None joins a union wherever the optional comes from: a parameter, a field,
# a returned value, an argument, a dictionary's value and a loop that tests it again (#2255).
class Holder:
    def __init__(self, m: int | None) -> None:
        self.m = m


def maybe(k: int) -> int | None:
    return k if k > 1 else None


def from_parameter(m: int | None) -> int | str:
    y: int | str = "none"
    if m is not None:
        y = m
    return y


def from_field(h: Holder) -> int | str:
    if h.m is None:
        return "none"
    return h.m


def show(v: int | str) -> None:
    print(v)


def as_argument(k: int) -> None:
    m = maybe(k)
    if m is not None:
        show(m)
    d: dict[str, int | str] = {}
    if m is not None:
        d["m"] = m
    print(d)


def in_loop(k: int) -> int | str:
    m = maybe(k)
    y: int | str = "none"
    while m is not None:
        y = m
        m = maybe(m - 2)
    return y


def widened(k: int) -> None:
    m = maybe(k)
    y: int | float | None = None
    if m is not None:
        y = m
    z: int | str | None = m
    print(y, z)


print(from_parameter(5), from_parameter(None))
print(from_field(Holder(7)), from_field(Holder(None)))
as_argument(4)
as_argument(0)
print([in_loop(k) for k in range(6)])
widened(2)
widened(1)
