# A class body's field names another module's Iterable alias that a from-import binds, here
# under another name (#1404). No other class of the program declares such a field.
from iterable_field_support.aliases import Ints as Far


class Bag:
    xs: Far

    def __init__(self, xs: Far) -> None:
        self.xs = xs


b = Bag([3, 1, 2])
print(sorted(b.xs), sum(b.xs), max(Bag((7, 9)).xs))
print([x * 2 for x in Bag(range(3)).xs])
