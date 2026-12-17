class C:
    def f(self) -> int:
        return 1

    g = f

    def h(self) -> int:
        return self.g() + 10


print(C().g(), C().h())
