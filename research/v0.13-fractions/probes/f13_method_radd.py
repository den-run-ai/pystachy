from fractions import Fraction


class Obj:
    def __radd__(self, v: Fraction) -> int:
        return 123

    def __rsub__(self, v: Fraction) -> str:
        return "rsub"


print(Fraction(1, 2) + Obj(), Fraction(1, 2) - Obj())


class NoOp:
    pass


try:
    print(Fraction(1, 2) * NoOp())
except TypeError as e:
    print("TypeError", e)
