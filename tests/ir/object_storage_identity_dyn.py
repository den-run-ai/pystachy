# pystachy: dynamic-any
# object_storage_identity.py in a module that opts in to dynamic Any: every module tracks numeric
# identity, so Point keeps a companion box beside x and y (.tbaa: offsets 24 and 32), which
# object_storage_identity.py, without the comment, does not
class Point:
    def __init__(self, x: int, y: float, tag: object) -> None:
        self.x = x
        self.y = y
        self.tag: object = tag


def point(n: int) -> list[Point]:
    return [Point(n, 1.5, "p")]


def total(ps: list[Point]) -> float:
    s = 0.0
    for p in ps:
        s += p.x + p.y
    return s


items: list[object] = [1, "a"]
print(total(point(3)), items[0] == 1, point(2)[0].tag)
