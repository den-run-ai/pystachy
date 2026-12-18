# error: assigned_subclass_try.py:25: error: expected P, got T
# The except clause may run after the try body gave x a T.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def boom() -> None:
    raise ValueError("x")


def f() -> None:
    x: T = P()
    try:
        x = T()
        boom()
    except ValueError:
        take(x)


f()
