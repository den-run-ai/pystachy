# A field that a method other than __init__ assigns first, three calls deep in methods compiled
# again for their results' joins. hasattr() reads it before any of them is called, which
# compiles the method that clears it (compiled whether called or not) first.
class Box:
    def __init__(self):
        self.k = 0

    def clear(self):
        self.last = 0

    def fill3(self, k):
        self.last = k
        if k > 0:
            return k
        return "none"

    def fill2(self, k):
        r = self.fill3(k)
        if k > 1:
            return [r]
        return 2.5

    def fill1(self, k):
        r = self.fill2(k)
        if k > 2:
            return (r, 0)
        return None


b = Box()
print(hasattr(b, "last"), getattr(b, "last", "unset"))
print(b.fill1(3), b.fill1(0), b.last, type(b.last).__name__, hasattr(b, "last"))
b.clear()
print(b.last, "last" in dir(b))
