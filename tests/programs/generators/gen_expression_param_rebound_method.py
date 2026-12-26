# A method's stored generator expression reads self's field and a parameter where it runs: the
# parameter's value after the method bound it again (#2265).
class Scale:
    def __init__(self, base: int) -> None:
        self.base = base

    def shifted(self, n: int) -> list[int]:
        g = (x + n + self.base for x in [1, 2, 3])
        n = 100
        return list(g)


print(Scale(1000).shifted(5))
