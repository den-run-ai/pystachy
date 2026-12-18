# error: assigned_subclass_loop.py:18: error: expected P, got T
# A later pass of the loop reads x after the loop gave it a T.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f(n: int) -> None:
    x: T = P()
    for i in range(n):
        take(x)
        x = T()


f(1)
