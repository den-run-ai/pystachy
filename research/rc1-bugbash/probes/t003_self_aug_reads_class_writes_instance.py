class C:
    x = 0
    def inc(self) -> int:
        self.x += 1
        return self.x

a = C()
b = C()
print(a.inc(), a.inc(), b.inc(), C.x)
C.x = 100
print(a.x, b.x, C().inc())
