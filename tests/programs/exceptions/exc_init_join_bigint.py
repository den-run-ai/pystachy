# pystachy: python-int
# A promoting int and a 64-bit int for one parameter of an exception class's __init__ without
# annotations: the promoting int, which holds both
class Overflow(Exception):
    def __init__(self, value, limit=None):
        super().__init__(value)
        self.value = value
        self.limit = limit


def check(n: int) -> None:
    if n > 10:
        raise Overflow(n, 10)
    raise Overflow(7)


for n in [2**70, 3]:
    try:
        check(n)
    except Overflow as e:
        print(e.value + 1, e.limit, e.args)
