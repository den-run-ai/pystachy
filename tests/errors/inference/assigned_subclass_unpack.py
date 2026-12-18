# error: assigned_subclass_unpack.py:22: error: expected P, got T
# Unpacking gives x a T.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def pair() -> tuple[T, int]:
    return T(), 1


def f() -> None:
    x: T = P()
    x, n = pair()
    take(x)


f()
