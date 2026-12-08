# A global that a function widens after the module's code read it (a join the code alone found),
# in a program whose imported module leaves a class out (defmods.order's Holder): the program's
# next pass compiles with the join from a new start, so that what the first pass's code made of
# the module is not kept.
print("main: start")
import defmods.order as o

total = 0


def add(x: float) -> None:
    global total
    total += x


add(1.5)
print(o.total(1), o.first(), total)
