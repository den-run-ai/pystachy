# error: expected Item, got int
# A field typed by its first compiled store, whose value's code stores an object into it first:
# the outer store's int is checked against that type, not stored in it; CPython prints 2 (#118)
class Item:
    def __init__(self, n: int) -> None:
        self.n = n


def pick(k):
    return k * 2


class B:
    def __init__(self):
        self.v = pick(self.first())

    def first(self):
        self.v = Item(7)
        return 1


b = B()
print(b.v)
