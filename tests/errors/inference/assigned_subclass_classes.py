# error: assigned_subclass_classes.py:23: error: expected P, got T
# The branches give x objects of different classes: nothing is held after them.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


class Q(P):
    pass


def f(c: bool) -> None:
    x: T = P()
    if c:
        x = Q()
    take(x)


f(False)
