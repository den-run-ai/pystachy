# error: assigned_subclass_global.py:24: error: expected P, got T
# A module's variable may be assigned by any function.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


x: T = P()


def reset() -> None:
    global x
    x = T()


reset()
take(x)
