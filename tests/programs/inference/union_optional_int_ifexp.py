# A conditional expression gives an int | str the int of a narrowed int | None, or another
# member where it is None (#2255).
def maybe(k: int) -> int | None:
    return k if k > 1 else None


def run(k: int) -> None:
    m = maybe(k)
    y: int | str = m if m is not None else 0
    z: int | str = "none" if m is None else m
    print(y, z)


run(3)
run(1)
