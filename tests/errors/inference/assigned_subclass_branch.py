# error: assigned_subclass_branch.py:19: error: expected P, got T
# Only one branch leaves x holding a P.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f(c: bool) -> None:
    x: T = P()
    if c:
        x = T()
    take(x)


f(False)
