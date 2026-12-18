# error: assigned_subclass_field.py:21: error: expected P, got T
# A field may be stored through another reference: only a local is followed.
class T:
    pass


class P(T):
    pass


def take(p: P) -> None:
    pass


class Holder:
    def __init__(self) -> None:
        self.x: T = P()

    def use(self) -> None:
        self.x = P()
        take(self.x)


Holder().use()
