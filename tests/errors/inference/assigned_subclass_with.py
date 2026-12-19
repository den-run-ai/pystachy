# error: assigned_subclass_with.py:33: error: expected P, got T
# A context manager may suppress an exception raised while x held a T.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


class Quiet:
    def __enter__(self) -> None:
        pass

    def __exit__(self, a: object, b: object, c: object) -> bool:
        return True


def boom() -> None:
    raise ValueError("x")


def f() -> None:
    x: T = P()
    with Quiet():
        x = T()
        boom()
        x = P()
    take(x)


f()
