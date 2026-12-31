# error: a Month member cannot become an Any value: an IntEnum member is an object of its class, where CPython's is also an int, which isinstance() of the Any value would find (give its .value)
# An IntEnum member stored as an object (here a list[object]'s item) stays rejected, though one
# passed to an int parameter of a method or an exception's __init__ compiles: an Any value of it
# would lose that it is an int
import enum


class Month(enum.IntEnum):
    JAN = 1


xs: list[object] = [Month.JAN]
print(xs)
