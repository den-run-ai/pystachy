from typing import Callable, ClassVar


class Calc:
    ops: ClassVar[list[Callable[[int, int], int]]] = []


def op(f: Callable[[int, int], int]) -> Callable[[int, int], int]:
    Calc.ops.append(f)
    return f


@op
def add(a: int, b: int) -> int:
    return a + b


@op
def mul(a: int, b: int) -> int:
    return a * b


print([f(3, 4) for f in Calc.ops], [f(3, 4) for f in Calc().ops], add(1, 1))
