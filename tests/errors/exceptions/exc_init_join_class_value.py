# error: parameter 'code' of E.__init__() needs a type annotation: it is passed str here and int at
# (a call of a class object passes a str, a construction an int: no runtime error for it)
class E(Exception):
    def __init__(self, code):
        self.code = code


class F(E):
    pass


first = E(3)
print(first.code)


def make(k: type[E], v: str) -> None:
    try:
        raise k(v)
    except E as e:
        print(e.code)


make(F, "a")
