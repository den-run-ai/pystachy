class Outer:
    class Inner:
        def __init__(self, a, b):
            self.a = a
            self.b = b
        def total(self):
            return self.a + self.b
    def make(self):
        return Outer.Inner(1, 2)

print(Outer().make().total(), Outer.Inner("x", "y").total())
