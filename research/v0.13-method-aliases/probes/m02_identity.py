class W:
    def scale(self, k: int) -> int:
        return k * 2

    grow = scale


w = W()
print(W.grow is W.scale, w.grow == w.scale, w.grow is w.scale)
f = w.grow
print(f(5), f == w.scale)
