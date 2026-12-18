# A class body's field names another module's Iterable alias through a name that this module
# binds to it (#1404). No other class of the program declares such a field.
from iterable_field_support import aliases

Ints = aliases.Ints


class Bag:
    xs: Ints

    def __init__(self, xs: Ints) -> None:
        self.xs = xs

    def total(self) -> int:
        t = 0
        for x in self.xs:
            t += x
        return t


live = [1, 2, 3]
b = Bag(live)
live.append(4)
print(b.total(), b.xs is live)
print(Bag((4, 5)).total(), Bag({6}).total(), Bag(range(4)).total())
