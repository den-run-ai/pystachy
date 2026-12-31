class C:
    double = lambda self, x: x * 2
    def triple(self, x: int) -> int:
        return x * 3

c = C()
print(c.double(4), c.triple(4), C.double(c, 5))
