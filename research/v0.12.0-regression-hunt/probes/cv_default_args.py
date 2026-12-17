class C:
    def m(self, x: int = 1, *args: int, k: str = "k", **kw: int) -> str:
        return f"{x} {args} {k} {sorted(kw.items())}"
c = C()
f = c.m
print(f(), f(2, 3, 4, k="z", q=1), C.m(c, 5))
