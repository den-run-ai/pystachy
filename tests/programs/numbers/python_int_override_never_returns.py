# pystachy: python-int
# return o.m() where every override of m raises, after a return of a tuple that holds a large
# int: the function returns that tuple, not a 64-bit tuple or None


class Shape:
    def fail(self, why: str):
        raise ValueError("shape: " + why)


class Square(Shape):
    def fail(self, why: str):
        raise KeyError("square: " + why)


def power(s: Shape, n: int):
    if n > 0:
        return (n ** 30, "ok")
    return s.fail("negative")


for s in [Shape(), Square()]:
    for n in [7, -1]:
        try:
            print(power(s, n))
        except (ValueError, KeyError) as e:
            print(type(e).__name__, e)
