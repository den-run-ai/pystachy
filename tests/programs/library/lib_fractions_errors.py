# The exceptions of Fraction's constructor, methods and operators, with CPython's messages: an
# operand of an unsupported type raises TypeError, and one whose class has the reflected method
# gets the call.
from fractions import Fraction


def attempt(label: str, fn) -> None:
    try:
        print(label, fn())
    except (TypeError, ValueError, ZeroDivisionError, OverflowError) as e:
        print(label, type(e).__name__, e)


class Meters:
    def __init__(self, n: int) -> None:
        self.n = n

    def __radd__(self, other: Fraction) -> str:
        return f"Meters.__radd__({other})"

    def __rdivmod__(self, other: Fraction) -> tuple[int, int]:
        return (self.n, 0)

    def __rpow__(self, other: Fraction) -> float:
        return float(other) ** self.n


a = Fraction(1, 2)
attempt("zero", lambda: Fraction(1, 0))
attempt("strzero", lambda: Fraction("1/0"))
attempt("bad", lambda: Fraction("1/2/3"))
attempt("blank", lambda: Fraction(" "))
attempt("decimal/", lambda: Fraction("1.5/2"))
attempt("inf", lambda: Fraction("inf"))
attempt("nanfloat", lambda: Fraction(float("nan")))
attempt("inffloat", lambda: Fraction(float("-inf")))
attempt("div0", lambda: a / Fraction(0))
attempt("div0int", lambda: a / 0)
attempt("rdiv0", lambda: 1 / Fraction(0))
attempt("floordiv0", lambda: a // 0)
attempt("mod0", lambda: a % Fraction(0))
attempt("pow0", lambda: Fraction(0) ** -1)
attempt("list", lambda: Fraction([1]))
attempt("twofloat", lambda: Fraction(1, 2.0))
attempt("twostr", lambda: Fraction("1", 2))
attempt("from_float", lambda: Fraction.from_float("x"))
attempt("from_float_inf", lambda: Fraction.from_float(float("inf")))
attempt("from_decimal", lambda: Fraction.from_decimal(1.5))
attempt("from_decimal_obj", lambda: Fraction.from_decimal(a))
attempt("limit", lambda: a.limit_denominator(0))
attempt("add_str", lambda: a + "x")
attempt("sub_list", lambda: a - [1])
attempt("floordiv_complex", lambda: a // 1j)
attempt("divmod_complex", lambda: divmod(a, 1j))
attempt("lt_str", lambda: a < "x")
attempt("gt_str", lambda: "x" > a)
attempt("eq_str", lambda: a == "x")
attempt("ne_str", lambda: a != "x")
attempt("radd", lambda: a + Meters(3))
attempt("rdivmod", lambda: divmod(a, Meters(4)))
attempt("rpow", lambda: a ** Meters(2))
attempt("rsub", lambda: a - Meters(3))
