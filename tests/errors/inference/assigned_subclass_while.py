# error: assigned_subclass_while.py:21: error: expected P, got T
# The loop's test gives x a T before it reads x again.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def step(p: P, other: T) -> bool:
    return False


def f() -> None:
    x: T = P()
    while step(x, (x := T())):
        pass


f()
