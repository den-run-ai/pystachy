# A chained assignment in __init__ declares every attribute target as a field, as separate
# assignments of its value would, left to right (#757)
class Node:
    def __init__(self) -> None:
        self.n = 0


def make() -> list[int]:
    print("make")
    return [1, 2]


class C:
    def __init__(self, s: str) -> None:
        print(hasattr(self, "b"))
        self.a = self.b = 3
        print(hasattr(self, "b"), getattr(self, "b", "missing"))
        self.x = self.y = self.z = s
        self.p = self.q = Node()
        self.l = self.m = make()
        self.u = self.v = None
        self.w = k = self.h = 1.5
        print(k)
        self.t = self.i, self.j = (1, "two")

    def later(self) -> None:
        self.b = 2.5
        self.p.n += 1
        self.l.append(3)
        self.u = 7
        self.v = "v"


c = C("s")
c.y = "y"
print(c.a, c.b, c.x, c.y, c.z, c.w, c.h, c.t, c.i, c.j)
c.later()
print(c.a, c.b, c.p.n, c.q.n, c.p is c.q, c.l, c.m, c.l is c.m, c.u, c.v)
names = ""
for k in vars(c).keys():
    names += k + " "
print(names)
