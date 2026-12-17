from typing import Callable, ClassVar
def neg(x: int) -> int:
    return -x
def plus(x: int, y: int = 10) -> int:
    return x + y
class G:
    f: ClassVar[Callable[[int], int]] = abs
class H(G):
    f: ClassVar[Callable[[int], int]] = neg
print(G.f(-3), H.f(-3), G().f(-3))
for o in [G(), H()]:
    try:
        print(o.f(-3))
    except TypeError as e:
        print("TypeError")
class K:
    p: ClassVar[Callable[..., int]] = plus
print(K.p(1), K.p(1, 2))
try:
    print(K().p(1))
except TypeError:
    print("TypeError")
