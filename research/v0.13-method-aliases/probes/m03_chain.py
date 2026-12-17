class W:
    def scale(self, k: int) -> int:
        return k + 1

    grow = scale
    enlarge = grow


print(W().enlarge(1), W().grow(2), W().scale(3))
