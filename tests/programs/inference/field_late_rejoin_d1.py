# A field that a method other than __init__ assigns first, in a method compiled again for its
# result's join. hasattr() reads it before that method is called, which compiles the method that
# clears it (compiled whether called or not) first.
class Box:
    def __init__(self):
        self.k = 0

    def clear(self):
        self.last = 0

    def fill(self, k):
        self.last = k
        if k > 0:
            return [k]
        return 2.5


b = Box()
print(hasattr(b, "last"), getattr(b, "last", "unset"))
print(b.fill(3), b.fill(0), b.last, type(b.last).__name__, hasattr(b, "last"))
b.clear()
print(b.last, "last" in dir(b))
