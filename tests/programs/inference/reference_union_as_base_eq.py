# pystachy: dynamic-any
# (a field declared A | B passed as their base class in __eq__, which a comparison of boxes
# compiles for each type that the other operand may have: the union converts there too)
class Node:
    def __init__(self, n: int) -> None:
        self.n = n


class A(Node):
    pass


class B(Node):
    pass


def getn(x: Node) -> int:
    return x.n


class Box:
    def __init__(self, u: A | B) -> None:
        self.u = u

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Box) and getn(self.u) == getn(other.u)


p = Box(A(1))
q = Box(B(1))
print(p == q)
print(q in [3, p])
print(p == Box(A(2)))
print(p == 3)
