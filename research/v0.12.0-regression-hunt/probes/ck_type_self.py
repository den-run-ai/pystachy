from typing import Callable, ClassVar


def dbl(x: int) -> int:
    return x * 2


def inc(x: int) -> int:
    return x + 1


class Step:
    op: ClassVar[Callable[[int], int]] = dbl

    def apply(self, v: int) -> int:
        return type(self).op(v)


class Inc(Step):
    op: ClassVar[Callable[[int], int]] = inc


print([s.apply(5) for s in [Step(), Inc(), Step()]], Step.op(1), Inc.op(1))
Step.op = inc
print([s.apply(5) for s in [Step(), Inc()]])
