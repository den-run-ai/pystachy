from typing import NamedTuple

class Pt(NamedTuple):
    x: int
    y: int = 0

p = Pt(3)
q = p._replace(y=5)
print(p, q, q.x + q.y, p == (3, 0), tuple(q), Pt._fields)
