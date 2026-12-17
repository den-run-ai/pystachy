class Stack(list[int]):
    pass


class H:
    def __init__(self) -> None:
        self.v: list[int] = [1]


h = H()
h.v = Stack([4])
t = h.v
h.v += [6]
print(type(h.v).__name__, h.v is t, t)
