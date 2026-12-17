# fractions.Fraction (lib/fractions.py, a port of CPython's): construction, the operators with
# Fractions, ints, bools and floats on either side, comparisons, hashes, conversions and the
# methods, in a module that does not opt in to promoting ints.
import copy
import math
from fractions import Fraction

a = Fraction(3, 4)
b = Fraction("1/3")
print(a, b, repr(a), Fraction(), Fraction(7), Fraction(-6, 4), Fraction(10, -8), Fraction(True))
print(Fraction(Fraction(1, 7), 5), Fraction(Fraction(1, 7), Fraction(2, 3)), Fraction(3, Fraction(1, 2)))
print(Fraction("314"), Fraction("-35/4"), Fraction("3.1415"), Fraction("-47e-2"), Fraction(" 1_000.5e3 "))
print(Fraction("  -0.5E-2  "), Fraction("1_000/3_0"), Fraction(".5"), Fraction("5."), Fraction("+3"))
print(Fraction(1.47), Fraction(2.25), Fraction(-0.0), Fraction(5e-324).denominator > 0)
print(Fraction(numerator=3, denominator=6), Fraction(denominator=4), Fraction(numerator="2.5"))
print(a.numerator, a.denominator, a.as_integer_ratio(), a.is_integer(), Fraction(4, 2).is_integer())
print(a.real, a.imag, a.conjugate(), bool(Fraction(0)), bool(a), str(Fraction(-5, 1)))

print(a + b, a - b, a * b, a / b, a // b, a % b, divmod(a, b))
print(a + 1, 1 + a, a - 1, 1 - a, a * 2, 2 * a, a / 2, 2 / a, a // 2, 2 // a, a % 2, 2 % a)
print(divmod(a, 2), divmod(2, a), a + True, True - a)
print(a + 0.5, 0.5 + a, a - 0.25, 0.25 - a, a * 1.5, 1.5 * a, a / 0.25, 0.25 / a)
print(a // 0.5, 0.5 // a, a % 0.5, 0.5 % a, divmod(a, 0.5), divmod(5.5, a))
print(a ** 2, a ** -2, Fraction(-2, 3) ** -3, Fraction(-2, 3) ** 3, a ** 0, Fraction(0) ** 2)
print(a ** 0.5, Fraction(4) ** Fraction(2), Fraction(4) ** Fraction(1, 2), 2 ** Fraction(3))
print(2 ** Fraction(-2), 9 ** Fraction(1, 2), 2.0 ** Fraction(1, 2), 2.0 ** Fraction(3))
print(-a, +a, abs(Fraction(-5, 3)), int(Fraction(-7, 2)), int(Fraction(7, 2)), float(Fraction(1, 3)))
print(math.floor(Fraction(-7, 2)), math.ceil(Fraction(-7, 2)), math.trunc(Fraction(-7, 2)))
print(round(Fraction(7, 2)), round(Fraction(5, 2)), round(Fraction(-5, 2)), round(Fraction(1234567, 1000), 2))
print(round(Fraction(1234567, 1000), -2), round(Fraction(25, 10), 0), round(Fraction(-1234, 100), 1))

print(a == Fraction(6, 8), a == 0.75, a == 1, Fraction(2) == 2, Fraction(1) == True, a != b, a != 0.75)
print(a < b, a > b, a <= 1, a >= 0.5, 1 < a, 0.5 < a, a < 1.0, 2 >= a, True > a)
print(Fraction(1, 3) < float("inf"), Fraction(-10**6) > float("-inf"), a == float("nan"), a < float("nan"))
print(hash(a), hash(Fraction(2)) == hash(2), hash(Fraction(1, 2)) == hash(0.5), hash(Fraction(-1)))
print(hash(Fraction(1, 3)), hash(Fraction(-7, 5)), hash(Fraction(10**6, 7)))

print(Fraction("3.141592653589793").limit_denominator(10), Fraction("3.141592653589793").limit_denominator(100))
print(Fraction(4321, 8765).limit_denominator(10000), Fraction(1.1).limit_denominator())
print(Fraction(7, 3).limit_denominator(1), Fraction(-7, 3).limit_denominator(2), Fraction(5, 2).limit_denominator(1))
print(Fraction.from_float(0.3), Fraction.from_float(3), Fraction.from_float(-2.5))
print(Fraction.from_decimal(7), Fraction.from_decimal(True))

xs = [Fraction(5, 3), Fraction(1, 2), Fraction(-2), Fraction(7, 4)]
print(sorted(xs), min(xs), max(xs), sum(xs), sum(xs, Fraction(1, 100)), sorted(xs, reverse=True)[0])
d = {Fraction(1, 2): "half", Fraction(2): "two"}
print(d[Fraction(2, 4)], d.get(Fraction(4, 2)), Fraction(1, 2) in {Fraction(2, 4)})
print(len({Fraction(1, 2), Fraction(2, 4), Fraction(3, 6)}), copy.copy(a) is a, copy.deepcopy(a) is a)
h = Fraction(0)
for k in range(1, 31):
    h += Fraction(1, k)
print(h, float(h), h.limit_denominator(1000))


class Money(Fraction):
    pass


m = Money(3, 4)
print(m, repr(m), type(m).__name__, m + 1, type(m + 1).__name__, type(+m).__name__, isinstance(m, Fraction))
print(m == Fraction(3, 4), hash(m) == hash(Fraction(3, 4)))
