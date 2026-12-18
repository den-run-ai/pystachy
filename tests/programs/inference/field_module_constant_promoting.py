# A constant of a module whose ints promote (# pystachy: python-int) types no field from its
# spelling: the field's first compiled store types it with the global's promoting int.
from bigconsts import BIG


class Holder:
    def __init__(self) -> None:
        self.big = BIG


print(Holder().big)
