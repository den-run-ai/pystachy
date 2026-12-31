# pystachy: python-int
# A builtin method's arguments after a promoting int, which are evaluated before the method
# narrows it (#2236), are typed as the method takes them: an empty display in a conditional
# expression, a boolean operator or an operator, and list(), take the item or value type.
def pos() -> int:
    return 1


def run(c: bool) -> None:
    n = pos() + 0
    xs: list[list[int]] = [[1]]
    xs.insert(n, [] if c else [2])
    d: dict[int, list[str]] = {}
    d.setdefault(n, [] if c else ["x"]).append("y")
    ys: list[list[int] | None] = [None]
    ys.insert(n, None if c else [])
    zs: list[dict[str, int]] = [{}]
    zs.insert(n, {} if c else {"a": 1})
    ss: list[set[int]] = [{0}]
    ss.insert(n, set() if c else {1})
    ws: list[list[int]] = [[0]]
    ws.insert(n, list())
    ws.insert(n, [] + [])
    ws.insert(n, [] or [7])
    print(xs, d, ys)
    print(zs, ss, ws)


run(True)
run(False)
