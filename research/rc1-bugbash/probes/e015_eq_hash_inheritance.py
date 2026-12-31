class P:
    def __init__(self, x: int) -> None:
        self.x = x
    def __eq__(self, o: object) -> bool:
        return isinstance(o, P) and o.x == self.x
    def __hash__(self) -> int:
        return hash(self.x)

class Q(P):
    pass

print(P(1) == Q(1), Q(1) == P(1), len({P(1), Q(1), P(2)}), P(1) != Q(2))
