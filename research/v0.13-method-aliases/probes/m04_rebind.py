class W:
    def scale(self, k: int) -> int:
        return k + 1

    def other(self, k: int) -> int:
        return k - 1

    grow = scale
    grow = other


print(W().grow(10), W().scale(10))
