# error: assigned_subclass_nonlocal.py:23: error: expected P, got T
# A nested function assigns x: a call may have run it.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f() -> None:
    x: T = P()

    def reset() -> None:
        nonlocal x
        x = T()

    reset()
    take(x)


f()
