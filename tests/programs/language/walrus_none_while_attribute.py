# A while test that has two copies (walrus_none_while_again.py) still narrows an attribute for
# the body, which either copy enters: each copy tests it, and the body reads it again.
class Box:
    def __init__(self) -> None:
        self.x: int | None = 5


class Shape:
    def __init__(self, sides: int) -> None:
        self.sides = sides


class Square(Shape):
    def __init__(self) -> None:
        super().__init__(4)
        self.area = 9


class Holder:
    def __init__(self, s: Shape) -> None:
        self.s = s


DEBUG = False


def twice(v: int) -> int:
    return v * 2


def grow(q: Square) -> int:
    q.area += 1
    return q.area


def attribute(b: Box, p=None) -> None:
    # both copies test b.x, so the body may pass it where an int is expected
    n = 0
    while max(p or 0, (p := n + 1)) < 4 and b.x is not None:
        print(twice(b.x))
        n += 1
        if n == 2:
            b.x = 7
    print("attribute", p, n)


def cleared(b: Box, p=None) -> None:
    # ... and the second copy tests it again: the body clears it
    n = 0
    while [print("was", p), (p := n + 1)] and b.x is not None and n < 5:
        print(twice(b.x))
        n += 1
        if n == 2:
            b.x = None
    print("cleared", p, n, b.x)


def flag(b: Box, p=None) -> None:
    # the read before the := runs only where DEBUG is set
    n = 0
    while (DEBUG and print("prev", p), (p := n + 1)) and b.x is not None and n < 3:
        print(twice(b.x))
        n += 1
    print("flag", p, n)


def subclass(h: Holder, p=None) -> None:
    # an attribute that both copies narrow to a class; the body replaces the object
    n = 0
    while [print("was", p), (p := n + 1)] and n < 4 and isinstance(h.s, Square):
        print(grow(h.s), h.s.sides)
        n += 1
        if n == 2:
            h.s = Shape(3)
    print("subclass", p, h.s.sides)


def stored(b: Box, y: int | None, p=None) -> None:
    # a := that stores the same type in both copies narrows its name for the body
    n = 0
    while [print("was", p), (p := n + 1)] and (y := n) is not None and b.x is not None and n < 3:
        print(twice(b.x), twice(y))
        n += 1
        b.x = None if n == 2 else n * 10
    print("stored", p, y, b.x)


attribute(Box())
cleared(Box())
flag(Box())
subclass(Holder(Square()))
stored(Box(), None)
