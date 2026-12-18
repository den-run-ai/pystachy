# pystachy: python-int
# Fields given set() whose first fill adds an int past 64 bits or a tuple holding -2**63: the
# set holds it as a set of that type does (#118, #2136)
class Big:
    def __init__(self) -> None:
        self.s = set()


class Tuple:
    def __init__(self) -> None:
        self.s = set()


a = Big()
a.s.add(2**80)
print(a.s, 2**80 in a.s)
b = Tuple()
b.s.add((-9223372036854775808, 2))
print(b.s, (-9223372036854775808, 2) in b.s)
