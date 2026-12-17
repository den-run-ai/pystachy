class W:
    def scale(self, k: int) -> int:
        return k * 3

    grow = scale


w = W()
g = getattr(w, "grow")
print(g(2), hasattr(W, "grow"), "grow" in W.__dict__, W.__dict__["grow"] is W.__dict__["scale"])
