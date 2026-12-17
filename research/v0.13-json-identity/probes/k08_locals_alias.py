# pystachy: dynamic-any
snapshot = locals


def test(a: int) -> None:
    x = a
    print(snapshot()["x"] is a, x > 0)


test(int("1000"))
