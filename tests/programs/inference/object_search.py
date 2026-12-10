# Searches of items annotated object, in a program where no module opts in to dynamic Any:
# x in l, t.index(x) and t.count(x) test each item for the same object and then ==, item on the
# left, as CPython does. The same object of a class is found without its __eq__, other items ask
# it in order (an int's == declines, so P's reflected __eq__ answers), and boxes of one number,
# separate objects there, are equal ones (docs/dynamic-any.md#object-storage)


class P:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, o: object) -> bool:
        print("P.eq", self.n)
        return isinstance(o, P) and o.n == self.n


p = P(1)
t: tuple[object, ...] = (1, "a", 2.5, None, p, P(2))
print(t.index(2.5), t.count(1), t.index("a"), t.count(None), t.index(None))
l: list[object] = [1, "a", 2.5, None, p, P(2)]
print(p in l, t.count(p))
print(P(2) in l, t.index(P(2)))
print(7 in l, 2.5 not in l, "b" in l, None in l)
ft: tuple[object, object, object] = (p, 1, "s")
print(p in ft, P(1) in ft, 1 in ft, "s" in ft, ft.index(1), ft.count(P(9)))
n = 300
u: tuple[object, ...] = (n, n, 300.0, True)
w: list[object] = [n, 300.0]
print(u.count(n), u.index(300.0), n in w, u.count(1), u.index(True), w.count(n), w.index(300))
try:
    t.index(9)
except ValueError as e:
    print(e)
