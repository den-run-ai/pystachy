# pystachy: python-int
# An object value looked up in a dict of int keys that holds ints past 64 bits (#2060), where the
# module opts in to promoting ints: such a key is found by the values equal to it, and only by
# them, as CPython finds it


class K:
    def __init__(self, v: int) -> None:
        self.v = v

    def __eq__(self, o: object) -> bool:
        return o == self.v

    def __hash__(self) -> int:
        return hash(self.v)


d: dict[int, str] = {2**70: "wide", 5: "five"}
vals: list[object] = [2**70, 2.0**70, 5, 5.0, -(2**63), float(-(2**63)), 2**71, -(2**70), True]
for v in vals:
    print(repr(v), v in d, d.get(v, "-"))
for k in [K(2**70), K(-(2**63)), K(-4), K(5), K(2**70 + 1)]:
    q: object = k
    print(k.v, q in d, d.get(q, "-"))
c: object = complex(-9223372036854775808.0, 0.0)
print(d.pop(c, "absent"), len(d), 2**70 in d)
m: dict[int, str] = {-(2**63): "min", 2**64: "big", -4: "m4"}
for k in [K(-(2**63)), K(2**64), K(-4), K(-(2**63) - 2305843009213693951)]:
    q2: object = k
    print(k.v, q2 in m, m.get(q2, "-"))
f: object = 2.0**64
print(f in m, m.get(f, "-"))
w: object = K(2**64)
del m[w]
print(sorted(m))
x: object = 2**70
print(d.pop(x), sorted(d))
