# A field typed by its first compiled store, whose value's code stores into it first: that inner
# store types it (str), and the outer store (int) joins it, so the outer value is kept (#118)
def pick(k):
    return k * 2


class B:
    def __init__(self):
        self.v = pick(self.first())

    def first(self):
        self.v = "s"
        return 1


b = B()
print(b.v)
