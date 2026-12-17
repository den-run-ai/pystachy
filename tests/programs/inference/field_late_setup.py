# A field that only a later method assigns: an object lacks it until that runs, so a read
# before raises AttributeError, and hasattr(), getattr() and dir() see it once it does. Also a
# class without __init__, a method whose parameter types the field, a field two methods give
# different types, and one whose store is annotated, read by a method compiled first.


class Counter:
    def start(self):
        self.n = 0

    def inc(self, k):
        self.n += k


class Board:
    def __init__(self, size):
        self.size = size

    def count(self):
        return len(self.cells)

    def setup(self, k):
        self.cells: list[int] = [0] * (self.size * k)
        self.label = "b%d" % k


class Box:
    def __init__(self):
        self.k = 0

    def set_int(self):
        self.val = 1

    def set_str(self):
        self.val = "one"


c = Counter()
try:
    print(c.n)
except AttributeError as e:
    print("AttributeError", e)
print(hasattr(c, "n"), getattr(c, "n", -1), "n" in dir(c))
c.start()
c.inc(3)
c.inc(4)
print(c.n, hasattr(c, "n"), getattr(c, "n", -1), "n" in dir(c))
b = Board(3)
b.setup(2)
print(b.count(), b.label)
x = Box()
x.set_int()
print(x.val)
x.set_str()
print(x.val)
