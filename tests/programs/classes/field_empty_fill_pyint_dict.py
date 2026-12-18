# pystachy: python-int
# Fields given {} whose first store is an item assignment of an int past 64 bits or a tuple
# holding -2**63, as key or value: the dict holds them as a dict of that type does (#118, #2136)
class TupleValue:
    def __init__(self) -> None:
        self.d = {}


class TupleKey:
    def __init__(self) -> None:
        self.d = {}


class BigValue:
    def __init__(self) -> None:
        self.d = {}


class BigKey:
    def __init__(self) -> None:
        self.d = {}


class BigBoth:
    def __init__(self) -> None:
        self.d = {}


a = TupleValue()
a.d["x"] = (-9223372036854775808,)
print(a.d["x"], a.d)
b = TupleKey()
b.d[(-9223372036854775808, 1)] = "v"
print(b.d[(-9223372036854775808, 1)], b.d)
c = BigValue()
c.d["x"] = 2**80
print(c.d["x"] + 1, c.d)
e = BigKey()
e.d[2**80] = "v"
print(e.d[2**80], e.d)
f = BigBoth()
f.d[2**70] = 2**80
f.d[2**70] += 1
print(f.d)
