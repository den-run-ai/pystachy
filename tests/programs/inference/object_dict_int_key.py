# An object value looked up in a dict of int keys (#2060): hashed by CPython's hash and compared
# with ==, so 2, True and 2.0 find their keys, a str or 2.5 finds none, and an object whose
# __hash__ matches a key's is compared with it by __eq__
d = {i: str(i) for i in range(5)}
for v in [0, 1, 2, 4, 7, -1, 2**40, True, False, 2.0, 2.5, "2", None]:
    o: object = v
    print(repr(v), o in d, o not in d, d.get(o), d.get(o, "-"))
two: object = 2
print(d[two])
try:
    k7: object = 7
    print(d[k7])
except KeyError as e:
    print("KeyError", e)
counts: dict[int, int] = {}
counts[2] = 5
print(two in counts, counts.get(two), counts.pop(two), counts)
t: object = True
counts[1] = 9
print(counts.setdefault(t, 4), counts)


class H:
    def __init__(self, h: int, eq: bool) -> None:
        self.h = h
        self.eq = eq

    def __eq__(self, o: object) -> bool:
        print("H.eq", o)
        return self.eq

    def __hash__(self) -> int:
        print("H.hash")
        return self.h


for h in [H(3, True), H(3, False), H(99, True)]:
    q: object = h
    print(q in d, d.get(q))


def key() -> object:
    return 3


class Box:
    def __init__(self) -> None:
        self.f: object = 4


print(key() in d, Box().f in d, d.get(key()))


class Gone:
    def __eq__(self, o: object) -> bool:
        print("Gone.eq", o)
        del d[1]
        return True

    def __hash__(self) -> int:
        return 1


g: object = Gone()
print(g in d, sorted(d))
e8 = {i: i for i in range(8)}


class Clear:
    def __eq__(self, o: object) -> bool:
        print("Clear.eq", o)
        e8.clear()
        e8[0] = 0
        return True

    def __hash__(self) -> int:
        return 7


cl: object = Clear()
print(cl in e8, e8.get(cl), sorted(e8))
u: object = [1]
try:
    print(u in d)
except TypeError as e:
    print("TypeError", e)
