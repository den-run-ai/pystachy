# error: assigned_subclass_inner.py:19: error: expected P, got T (compiling
# A nested function reads x when it is called, not where it is defined.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f() -> None:
    x: T = P()

    def inner() -> None:
        take(x)

    x = T()
    inner()


f()
