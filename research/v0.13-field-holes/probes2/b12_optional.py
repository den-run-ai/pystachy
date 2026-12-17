class Item:
    def __init__(self, n: int):
        self.n = n


class B:
    def __init__(self):
        self.xs = []


def fill(b: B, flag: bool):
    value = None
    if flag:
        value = Item(37)
    b.xs.append(value)


b = B()
fill(b, True)
fill(b, False)
print(b.xs[0].n)
print(b.xs[1] is None)
