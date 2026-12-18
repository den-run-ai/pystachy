# error: assigned_subclass_del.py:19: error: expected P, got T
# x is bound again, to a T, after del.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f() -> None:
    x: T = P()
    del x
    x = T()
    take(x)


f()
