from typing import Callable, ClassVar


def boom(x: int) -> int:
    if x < 0:
        raise ValueError("neg " + str(x))
    return x


class Guard:
    check: ClassVar[Callable[[int], int]] = boom

    def safe(self, v: int) -> int:
        try:
            return Guard.check(v)
        except ValueError as e:
            print("caught", e)
            return 0


g = Guard()
print(g.safe(3), g.safe(-2))
