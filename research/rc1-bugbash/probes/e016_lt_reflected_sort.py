class V:
    def __init__(self, n: int) -> None:
        self.n = n
    def __lt__(self, o: "V") -> bool:
        return self.n < o.n
    def __repr__(self) -> str:
        return f"V{self.n}"

vs = [V(3), V(1), V(2)]
print(sorted(vs), max(vs), min(vs), V(1) > V(0))
