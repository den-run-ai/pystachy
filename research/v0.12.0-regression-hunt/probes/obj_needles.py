from collections import deque
class P:
    def __init__(self, v: int) -> None:
        self.v = v
    def __eq__(self, o: object) -> bool:
        return isinstance(o, P) and o.v == self.v
xs: list[P] = [P(1), P(2), P(2)]
needle: object = P(2)
print(needle in xs, xs.count(P(2)), xs.index(P(2)), P(3) in xs, 5 in xs)
dq: deque[P] = deque(xs)
print(P(2) in dq, dq.count(P(2)), dq.index(P(1)), 7 in dq)
dq.remove(P(2))
print(len(dq), [p.v for p in dq])
ys: list[int] = [1, 2]
print(1.0 in ys, ys.index(True), ys.count(2.0))
