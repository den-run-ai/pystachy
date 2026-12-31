class Calc:
    def add(self, a: int, b: int) -> int:
        return a + b

c = Calc()
print(c.add(*map(int, ["4", "5"])), c.add(*[1, 2]), Calc.add(c, *(3, 4)))
