# error: assigned_subclass_operand.py:21: error: expected P, got T
# The first argument is read before the second gives x a P.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def both(p: P, other: T) -> None:
    pass


def f() -> None:
    x: T = T()
    both(x, (x := P()))


f()
