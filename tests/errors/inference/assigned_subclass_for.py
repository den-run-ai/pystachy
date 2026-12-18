# error: assigned_subclass_for.py:19: error: expected P, got T
# The for statement gives x each T of the list.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


def f(ts: list[T]) -> None:
    x: T = P()
    for x in ts:
        pass
    take(x)


f([T()])
