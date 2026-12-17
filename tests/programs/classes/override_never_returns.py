# return o.m() where every override of m raises: its function returns what its other
# returns do, as with a direct call of a function that never returns


class Shape:
    def fail(self, why: str):
        raise ValueError("shape: " + why)


class Square(Shape):
    def fail(self, why: str):
        raise KeyError("square: " + why)


def area(s: Shape, n: int) -> int:
    if n > 0:
        return n * n
    return s.fail("negative")


def label(s: Shape, n: int):
    if n > 0:
        return (n, "ok")
    return s.fail("negative")


def side(s: Shape, n: int) -> float:
    if n <= 0:
        return s.fail("empty")
    return n ** 0.5


for s in [Shape(), Square()]:
    for n in [4, -1]:
        try:
            print(area(s, n), label(s, n), side(s, n))
        except (ValueError, KeyError) as e:
            print(type(e).__name__, e)
