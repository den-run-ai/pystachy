# An int read from an int | None that a None test narrowed is stored in an int | str as it is:
# the typed-IR checker takes the int from the optional's box (#2255).
def maybe(k: int) -> int | None:
    return k if k > 1 else None


def run(k: int) -> None:
    m = maybe(k)
    y: int | str = 0
    if m is not None:
        y = m
    print(y)


run(3)
run(1)
