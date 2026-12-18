# -v is what V.__neg__ returns, which types the field at its first compiled store.
class V:
    def __init__(self, x: int) -> None:
        self.x = x

    def __neg__(self) -> int:
        return -self.x


class A:
    def __init__(self, v: V) -> None:
        self.n = -v


print(A(V(3)).n)
