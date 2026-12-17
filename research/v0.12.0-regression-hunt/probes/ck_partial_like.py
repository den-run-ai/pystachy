from typing import Callable, ClassVar


def make_scaler(k: int) -> Callable[[int], int]:
    def s(x: int) -> int:
        return x * k
    return s


class Unit:
    to_mm: ClassVar[Callable[[int], int]] = make_scaler(1)


class Cm(Unit):
    to_mm: ClassVar[Callable[[int], int]] = make_scaler(10)


class M(Unit):
    to_mm: ClassVar[Callable[[int], int]] = make_scaler(1000)


print([u.to_mm(3) for u in [Unit, Cm, M]], Cm.to_mm(Unit.to_mm(2)))
