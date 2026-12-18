# error: cannot infer the type of field 'a', an empty list so far, where it is read here before code that fills it
# Two fields given [] that extend each other before either has items of another source: no fill
# types them where the first is read; CPython prints [] [7] (#118)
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
