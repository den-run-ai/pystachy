from typing import Callable, ClassVar
class Op:
    f: ClassVar[Callable[[int], int]] = abs
    def apply(self, v: int) -> int:
        return type(self).f(v)
class Sub(Op):
    pass
print(Op().apply(-2), Sub().apply(-2), Op.f(-1), Sub.f(-1))
Op.f = lambda v: v * 3
print(Op().apply(-2), Sub().apply(-2), Op.f(-1), Sub.f(-1))
Sub.f = lambda v: v - 1
print(Op().apply(-2), Sub().apply(-2), Op.f(-1), Sub.f(-1))
