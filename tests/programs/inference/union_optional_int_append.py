# A list of int | str takes the int of a narrowed int | None as an argument (#2255).
def maybe(k: int) -> int | None:
    return k if k > 1 else None


def run() -> None:
    xs: list[int | str] = []
    for k in range(4):
        m = maybe(k)
        xs.append(m if m is not None else 0)
        xs.append("none" if m is None else m)
    print(xs)


run()
