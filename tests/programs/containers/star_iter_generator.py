# *x in a display, where x's class iterates by an __iter__ that yields (bytearray's does): its
# items are taken where the star stands, as a new list, as CPython's LIST_EXTEND takes them
def rt(s: str) -> str:
    return s


class Pair:
    def __init__(self, a: int, b: int) -> None:
        self.a = a
        self.b = b

    def __iter__(self):
        print("iterating")
        yield self.a
        yield self.b


def grow(b: bytearray, v: int) -> None:
    b.append(v)


b = bytearray(b"xy")
print([*b])
print((*b, 1))
xs: list[object] = [*b]
print(xs)
ys = [*b]
grow(b, 122)
print(ys, [*b], len(b))
print([*bytearray()], (*bytearray(), 0))
print(rt("{} {}").format(*b))
print(rt("{} {} {}").format(1, *b))
p = Pair(3, 4)
print([0, *p, 5])
print((*p,))
q: list[object] = [*Pair(5, 6), "s"]
print(q)
