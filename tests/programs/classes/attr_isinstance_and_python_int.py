# pystachy: python-int
# An attribute's class, which isinstance() shows in a test whose later operand compares
# promoting ints: the comparison calls the runtime for an int past 64 bits and stores no
# attribute, so the body reads the attribute as the class the test showed (#2249: the IR
# check lost that across the call). A call that does store the attribute needs a new test.


class Shape:
    def sides(self) -> int:
        return 0


class Square(Shape):
    def __init__(self, n: int) -> None:
        self.n = n

    def sides(self) -> int:
        return 4


class Holder:
    def __init__(self, s: Shape) -> None:
        self.s = s


def grow(q: Square) -> int:
    q.n += 1
    return q.n


def in_while(h: Holder, p: int) -> None:
    n = 0
    while p >= 0 and isinstance(h.s, Square) and n < 2:
        print(grow(h.s))
        n += 1


def in_if(h: Holder, p: int) -> int:
    if isinstance(h.s, Square) and p < 10**30:
        return grow(h.s)
    return -1


def test_last(h: Holder, p: int) -> int:
    total = 0
    while total < 3 and p >= 0 and isinstance(h.s, Square):
        total += grow(h.s)
    return total


def nested(h: Holder, p: int, q: int) -> int:
    if isinstance(h.s, Square) and p * q > 10**20 and p + q != 0:
        return grow(h.s)
    return -1


def replace(h: Holder) -> bool:
    h.s = Shape()
    return True


def stored_between(h: Holder, p: int) -> int:
    if isinstance(h.s, Square) and replace(h) and p > 0:
        s = h.s
        if isinstance(s, Square):
            return grow(s)
        return s.sides()
    return -1


in_while(Holder(Square(1)), 0)
in_while(Holder(Square(10)), 10**40)
in_while(Holder(Square(1)), -(10**40))
in_while(Holder(Shape()), 5)
print(in_if(Holder(Square(5)), 7), in_if(Holder(Square(5)), 10**31), in_if(Holder(Shape()), 7))
print(test_last(Holder(Square(0)), 10**25), test_last(Holder(Shape()), 1))
print(nested(Holder(Square(2)), 10**15, 10**15), nested(Holder(Square(2)), 3, 4))
print(stored_between(Holder(Square(8)), 10**22), stored_between(Holder(Square(8)), 0), stored_between(Holder(Shape()), 1))
