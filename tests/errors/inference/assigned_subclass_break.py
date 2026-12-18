# error: assigned_subclass_break.py:23: error: expected P, got T
# The loop may end by break before x is given a P.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f(n: int) -> None:
    x: T = T()
    for i in range(n):
        if i == 1:
            break
        x = P()
    else:
        x = P()
    take(x)


f(3)
