# An object value looked up in a dict of int keys (#2060) by in, get(), [], pop() and
# setdefault(): hashed by CPython's hash and compared with ==, so 2, True and 2.0 find their
# keys, a str or 2.5 finds none, and an object whose __hash__ matches a key's is compared with
# it by __eq__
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
pc: dict[int, int] = {1: 10, 2: 20, 3: 30}
pf: object = 2.0
print(pc.pop(pf), pc)
pb: object = True
print(pc.pop(pb, -1), pc.pop(pb, -1), pc)
pm: object = 2.5
print(pc.pop(pm, -1), pm in pc, pc.get(pm, 0))
try:
    print(pc.pop(pm))
except KeyError as e:
    print("KeyError", e)
pc[2] = 20
pg: object = 3.0
print(pc.setdefault(pg, 0), pc)
pn: object = 4
print(pc.setdefault(pn, 40), sorted(pc.items()))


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
lo = -9223372036854775807 - 1
fz = {0: "z", lo: "m", 2**53: "b", 3: "t"}
for fv in [-0.0, float(lo), 2.0**63, 2.0**53, 3.0, 3.5, float("nan"), float("inf"), -1e300]:
    fo: object = fv
    print(repr(fv), fo in fz, fz.get(fo, "-"))
P = 2305843009213693951
kc = {5 + 2 * P: "c", 5: "a", 5 + P: "b"}


class Five:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, o: object) -> bool:
        print("Five.eq", o)
        return o == self.v

    def __hash__(self) -> int:
        return 5


for n in [5 + P, 5, 6]:
    fq: object = Five(n)
    print(fq in kc, kc.get(fq, "-"))
dk: object = Five(5 + 2 * P)
del kc[dk]
print(sorted(kc.items()))
