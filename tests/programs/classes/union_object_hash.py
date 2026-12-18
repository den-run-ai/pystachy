# hash() of a union that holds objects beside numbers and strs is its member's: the class's
# __hash__ (a subclass's too, -1 as -2), a number's own, None's


class Point:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        return self.n * 7

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Point) and other.n == self.n


class Origin(Point):
    def __hash__(self) -> int:
        return -1


class Plain:
    def __init__(self, n: int) -> None:
        self.n = n


def mixed(v: Point | int | str) -> int:
    return hash(v)


def wide(v: bool | float | int | Point | str) -> int:
    return hash(v)


def by_identity(v: Plain | int) -> int:
    return hash(v)


def maybe(v: Point | int | None) -> int:
    return hash(v)


print(mixed(Point(3)), mixed(4), mixed(-1), mixed("a") == hash("a"))
print(mixed(Origin(1)), wide(Origin(2)))
print(wide(True), wide(False), wide(2.5), wide(1.0), wide(7), wide(Point(2)), wide("s") == hash("s"))
plain = Plain(1)
print(by_identity(plain) == by_identity(plain), by_identity(plain) == hash(plain), by_identity(5))
print(by_identity(plain) == by_identity(Plain(1)))
print(maybe(Point(1)), maybe(9), maybe(None) == hash(None))
