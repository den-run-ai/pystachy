# a subclass overriding a builtin default with a stand-in for a C function keeps it unbound (#2117)
import operator
from typing import Callable, ClassVar


class Fold:
    step: ClassVar[Callable[[int, int], int]] = max

    def run(self, xs: list[int]) -> int:
        acc = xs[0]
        for x in xs[1:]:
            acc = self.step(acc, x)
        return acc


class Sum(Fold):
    step: ClassVar[Callable[[int, int], int]] = operator.add


for f in [Fold(), Sum()]:
    print(type(f).__name__, f.run([3, 9, 4]))
