class Pair:
    def __init__(self) -> None:
        self.a = []
        self.b = []

    def fill(self) -> None:
        for x in self.a:
            print(x)
        self.a.extend(self.b)
        self.b.extend(self.a)
        self.b.append(7)


p = Pair()
p.fill()
print(p.a, p.b)
