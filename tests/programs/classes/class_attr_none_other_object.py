# A class attribute bound to None without an annotation that a store through another object fills
# (b.item = v in a function): that store types it where it is compiled (once rejected).
class Box:
    item = None


def fill(b: Box, n: int) -> None:
    b.item = [n]


x = Box()
fill(x, 2)
print(x.item)
