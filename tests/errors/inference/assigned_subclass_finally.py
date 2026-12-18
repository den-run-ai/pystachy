# error: assigned_subclass_finally.py:23: error: expected P, got T
# The finally block also runs where the return left x a T.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f(c: bool) -> None:
    x: T = P()
    try:
        if c:
            x = T()
            return
        x = P()
    finally:
        take(x)


f(True)
