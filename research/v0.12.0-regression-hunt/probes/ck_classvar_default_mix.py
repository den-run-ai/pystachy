from typing import Callable, ClassVar


def neg(x: int) -> int:
    return -x


class G:
    f: ClassVar[Callable[[int], int]] = abs


class H(G):
    pass


class K(H):
    f: ClassVar[Callable[[int], int]] = neg


def call(g: G) -> int:
    return type(g).f(-3)


print(call(G()), call(H()), call(K()), G.f(-1), H.f(-1), K.f(-1))
H.f = neg
print(call(G()), call(H()), call(K()), G.f(-1), H.f(-1), K.f(-1))
