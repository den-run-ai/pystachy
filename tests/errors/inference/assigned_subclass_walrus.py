# error: assigned_subclass_walrus.py:24: error: expected P, got T
# The test's second operand may have given x a T where the test is false.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def no(t: T) -> bool:
    return False


def f(c: bool) -> None:
    x: T = P()
    if c and no(x := T()):
        pass
    else:
        take(x)


f(True)
