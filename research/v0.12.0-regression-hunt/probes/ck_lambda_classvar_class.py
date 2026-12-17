from typing import Callable, ClassVar


class Ops:
    add: ClassVar[Callable[[int, int], int]] = lambda a, b: a + b
    neg: ClassVar[Callable[[int], int]] = lambda a: -a


class More(Ops):
    neg: ClassVar[Callable[[int], int]] = lambda a: a - 1000


print(Ops.add(1, 2), Ops.neg(3), More.add(4, 5), More.neg(6))
print([c.neg(1) for c in [Ops, More]])
