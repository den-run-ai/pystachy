# pystachy: python-int
# Fields given [] or a list of None whose first fill is an int past 64 bits or a tuple holding
# -2**63 (append, insert, extend, item assignment): the list holds it as a list of that type
# does (#118, #2136)
class Append:
    def __init__(self) -> None:
        self.xs = []


class Insert:
    def __init__(self) -> None:
        self.xs = []


class AppendTuple:
    def __init__(self) -> None:
        self.xs = []


class InsertTuple:
    def __init__(self) -> None:
        self.xs = []


class Extend:
    def __init__(self) -> None:
        self.xs = []


class ExtendTuple:
    def __init__(self) -> None:
        self.xs = []


class NoneItems:
    def __init__(self) -> None:
        self.xs = [None, None]


a = Append()
a.xs.append(2**80)
print(a.xs, a.xs[0] + 1)
b = Insert()
b.xs.insert(0, 2**80)
b.xs.insert(0, 1)
print(b.xs)
c = AppendTuple()
c.xs.append((-9223372036854775808,))
print(c.xs, c.xs[0] == (-9223372036854775808,))
e = InsertTuple()
e.xs.insert(0, (1, -9223372036854775808))
print(e.xs)
f = Extend()
f.xs.extend([2**80, 1])
print(f.xs)
g = ExtendTuple()
g.xs.extend([(-9223372036854775808,)])
print(g.xs)
h = NoneItems()
h.xs[1] = (-9223372036854775808,)
print(h.xs)
