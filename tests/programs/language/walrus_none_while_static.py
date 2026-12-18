# The second copy of a while test (walrus_none_while_again.py) that the static types make
# false never goes on to the loop's body, which so keeps what the first copy's test showed
class Box:
    def __init__(self) -> None:
        self.x: int | None = 5


def twice(v: int) -> int:
    return v * 2


def attribute(b: Box, p=None) -> None:
    while p is None and (p := 1) and b.x is not None:
        print(twice(b.x))
        b.x = None
    print("attribute", p, b.x)


def local(y: int | None, p=None) -> None:
    # the body leaves y as it is: only the test of p ends the loop
    while p is None and (p := 1) and y is not None:
        print(twice(y))
    print("local", p, y)


def skipped(b: Box, p=None) -> None:
    # a continue goes on to the second copy, which ends the loop
    n = 0
    while p is None and (p := n + 1) and b.x is not None:
        n += twice(b.x)
        if n > 0:
            continue
        print("not reached")
    print("skipped", p, n)


def negated(y: int | None, p=None) -> None:
    while not (p is not None or not (p := 2)) and y is not None:
        print(twice(y) + p)
    print("negated", p, y)


attribute(Box())
local(5)
local(None)
skipped(Box())
negated(7)
