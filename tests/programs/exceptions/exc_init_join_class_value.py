# Class objects of an exception class without annotations, called: the arguments of those calls
# type its parameters as its other constructions do
class E(Exception):
    def __init__(self, code):
        super().__init__(f"code {code}")
        self.code = code


class F(E):
    pass


first = E(3)
print(first.code)


def make(k: type[E], v: int) -> None:
    try:
        raise k(v)
    except E as e:
        print(type(e).__name__, e.code, e)


make(F, 9)
make(E, 4)
kinds = {"e": E, "f": F}
for name in ["e", "f"]:
    try:
        raise kinds[name](5)
    except E as e:
        print(name, e.code, type(e).__name__)
