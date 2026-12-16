# Class patterns of classes that are not dataclasses: positional subpatterns follow a literal
# __match_args__, keywords select attributes, and nested patterns, guards, or-patterns and
# class attributes behave as in CPython
class Plain:
    def __init__(self) -> None:
        self.x = 1


class Point:
    __match_args__ = ("x", "y")

    def __init__(self, x: int, y: int) -> None:
        self.x = x
        self.y = y


class Box:
    def __init__(self, item: Point, label: str) -> None:
        self.item = item
        self.label = label


class Loud:
    __match_args__ = ("v",)

    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, other: object) -> bool:
        print("eq", self.v, other)
        return isinstance(other, Loud) and other.v == self.v


class Tagged:
    kind = "t"
    __match_args__ = ("kind", "n")

    def __init__(self, n: int) -> None:
        self.n = n


def axis(p: Point) -> str:
    match p:
        case Point(0, 0):
            return "origin"
        case Point(x, 0):
            return f"x-axis {x}"
        case Point(x=0, y=y):
            return f"y-axis {y}"
        case Point():
            return "other"
    return "?"


def where(b: Box) -> str:
    match b:
        case Box(item=Point(0, 0), label=label):
            return f"{label} at origin"
        case Box(item=Point(x, y), label="far") if x > 10:
            return f"far {x} {y}"
        case Box(item=Point(x=x)):
            return f"x {x}"
    return "?"


def maybe(p: Point | None) -> str:
    match p:
        case Point(1, _):
            return "one"
        case Point(x, _):
            return f"x {x}"
        case None:
            return "none"
    return "?"


match Plain():
    case Plain(x=x):
        print(x)
print(axis(Point(0, 0)), axis(Point(3, 0)), axis(Point(0, 4)), axis(Point(1, 1)))
print(where(Box(Point(0, 0), "a")), where(Box(Point(11, 2), "far")), where(Box(Point(3, 4), "b")))
print(maybe(Point(1, 9)), maybe(Point(2, 9)), maybe(None))
match Loud(1):
    case Loud(v=2) | Loud(v=1) as hit:
        print("hit", hit.v)
match Tagged(5):
    case Tagged("t", n) if n > 3:
        print("tagged", n)
p = Point(1, 2)
match p:
    case Point(1, y) if y > 5:
        print("big y")
    case Point(1, y):
        print("y is", y)
