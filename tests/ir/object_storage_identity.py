# Storage annotated object where no module opts in to dynamic Any: the value a field, variable or
# item annotated object holds is a box, but no code tracks numeric identity
# (docs/dynamic-any.md#identity-scope). Point keeps three slots, the tag's box at offset 16 and no
# companion box beside x or y (.tbaa), and its functions take no boxes of their arguments or
# result. object_storage_identity_dyn.py, which differs only in opting in, has those companions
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
