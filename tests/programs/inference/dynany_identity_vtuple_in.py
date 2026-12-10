# pystachy: dynamic-any
# x in t for a runtime-length tuple of floats in code that tracks numeric identity: an item that
# is x itself is found before == runs, so a NaN shared with the tuple is in it and another is not,
# as count() finds them (dynany_identity_vtuples.py)
def floats(ys: tuple[float, ...], x: float) -> None:
    print(x in ys, x not in ys, ys.count(x))


def maybe(ys: tuple[float | None, ...], x: float | None) -> None:
    print(x in ys, ys.count(x))


nan = float("nan")
other = float("nan")
floats((1.0, nan), nan)
floats((1.0, nan), other)
floats(tuple([nan]), nan)
maybe((None, nan), nan)
maybe((None, nan), None)
maybe((None, nan), other)
