# error: assigned_subclass_method.py:19: error: 'T' object has no method 'only'
# The variable keeps its class: a method that only the subclass has needs isinstance() first.
class T:
    pass


class P(T):
    def only(self) -> int:
        return 1


def proper(t: T) -> P:
    assert isinstance(t, P)
    return t


def f(x: T) -> int:
    x = proper(x)
    return x.only()


print(f(P()))
