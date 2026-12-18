# error: assigned_subclass_merged.py:17: error: expected P, got T
# One arm of the conditional expression is a T.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f(c: bool) -> None:
    x: T = P()
    take(x if c else T())


f(True)
