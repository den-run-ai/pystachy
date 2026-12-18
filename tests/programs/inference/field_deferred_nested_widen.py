# A field typed by its first compiled store, whose value's code stores an int into it first: the
# outer store's float widens it, and the float is what the field holds (#118)
def half(k):
    return k * 0.5


class B:
    def __init__(self):
        self.v = half(self.first())

    def first(self):
        self.v = 1
        return 3


b = B()
print(b.v, type(b.v).__name__)
