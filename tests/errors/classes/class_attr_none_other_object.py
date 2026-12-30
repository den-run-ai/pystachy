# error: cannot infer the type of class attribute 'item'; annotate it (item: T = ...)
# A store through another object (b.item = v) types no class attribute bound to None.
class Box:
    item = None


def fill(b: Box, n: int) -> None:
    b.item = [n]


x = Box()
fill(x, 2)
print(x.item)
