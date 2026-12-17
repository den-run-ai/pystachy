class C:
    def __init__(self, n: int) -> None:
        self.n = n
    def get(self) -> int:
        return self.n
    def add(self, k: int) -> int:
        return self.n + k
cs = [C(1), C(2)]
gs = [c.get for c in cs]
print([g() for g in gs], gs[0] == cs[0].get, gs[0] == gs[1], cs[0].get in gs)
m = C.add
print(m(cs[1], 5), list(map(C.get, cs)), sorted(cs, key=C.get)[0].n)
