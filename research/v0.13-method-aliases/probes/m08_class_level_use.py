class W:
    def scale(self, k: int) -> int:
        return k * 3

    grow = scale


print(W.grow(W(), 4), W.scale(W(), 4))
