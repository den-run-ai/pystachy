# A star of an object whose class defines __len__ and __iter__, in a call or a display: CPython asks
# its __len__ for a length hint after __iter__ (a TypeError from it only means no hint), and an
# error __iter__ raises leaves before any later argument runs
from collections.abc import Iterator


class Sized:
    def __init__(self, xs: list[int]) -> None:
        self.xs = xs

    def __len__(self) -> int:
        print("len", len(self.xs))
        return len(self.xs)

    def __iter__(self) -> Iterator[int]:
        print("iter")
        return iter(self.xs)


class NoHint:
    def __len__(self) -> int:
        raise TypeError("no length")

    def __iter__(self) -> Iterator[str]:
        return iter(["p", "q"])


class Boom:
    def __iter__(self) -> Iterator[int]:
        raise ValueError("no iteration")


def three(a: int, b: int, c: int) -> int:
    return a + b + c


def note(s: str) -> int:
    print("eval", s)
    return 0


s = Sized([1, 2])
print(three(*s, 5))
print(*s)
print([*s, 3], (0, *s))
print(*NoHint(), [*NoHint()])
try:
    print(note("before"), *Boom(), note("after"))
except ValueError as e:
    print("ValueError:", e)
try:
    print([note("first"), *Boom()])
except ValueError as e:
    print("ValueError:", e)
