class C:
    k = 4
    def m(self, n: int = k) -> int:
        return n * 2

print(C().m(), C().m(1))
