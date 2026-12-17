class W:
    def __init__(self, v: float):
        self.v = v

    def scale(self, k: float) -> "W":
        return W(self.v * k)

    grow = scale


w = W(2.0)
print(W.grow.__name__, W.scale.__name__, w.grow.__name__)
print(w.grow(3.0).v, w.scale(3.0).v)
