# A bare set or frozenset base takes its item type from the first item stored into one of its
# objects: add(), update(), |=, C(items) or super().__init__(items), in any function.
class Added(set):
    pass


a = Added()
a.add(3)
a.add(1)
print(repr(a), sorted(a), 3 in a)


class Updated(set):
    def fill(self) -> None:
        self.update(["x", "y"])


u = Updated()
u.fill()
print(sorted(u), len(u))


class Merged(set):
    pass


m = Merged()
m |= {"q", "p"}
print(sorted(m), type(m).__name__)


class Given(set):
    def __init__(self, n: int) -> None:
        super().__init__(range(n))
        self.n = n


g = Given(4)
print(repr(g), g.n)


class Made(frozenset):
    pass


f = Made((("a", 1), ("b", 2)))
print(sorted(f), len(f), ("a", 1) in f)
