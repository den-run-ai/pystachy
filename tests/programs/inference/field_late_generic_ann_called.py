from typing import Generic, TypeVar

T = TypeVar("T")


class Q(Generic[T]):
    def __init__(self, x: T) -> None:
        self.x = x


class P:
    def __init__(self) -> None:
        self.n = 3

    def get(self) -> int:
        return self.z.x

    def put(self, v) -> None:
        self.z: Q[int] = v


def show(p: P) -> None:
    if hasattr(p, "z"):
        print(p.get())
    else:
        print("absent")


show(P())
p = P()
p.put(Q(7))
show(p)
