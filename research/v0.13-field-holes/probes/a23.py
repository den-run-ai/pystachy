class Pair:
    def __init__(self) -> None:
        self.a = []
        self.b = []


p = Pair()
p.a = p.b = []
p.a.append(1)
p.b.append("x")
print(p.a, p.b)
