from fractions import Fraction

for s in ["3/4", " -1.5e-2 ", "1_000/3", "7", "-0", "2.5", "1e3", ".5", "5."]:
    print(repr(s), Fraction(s))
print(Fraction(0.1), Fraction.from_float(0.25), Fraction(0.1).limit_denominator(100))
print(Fraction(3.141592653589793).limit_denominator(1000), Fraction(6, -4), Fraction(-6, -4))
print(Fraction(5, 10).as_integer_ratio(), Fraction(Fraction(1, 2), Fraction(1, 3)))
print(Fraction(7, 3).is_integer(), Fraction(6, 3).is_integer())
for bad in ["abc", "1/0", "1//2", "", "1.2.3"]:
    try:
        Fraction(bad)
        print("accepted", bad)
    except (ValueError, ZeroDivisionError) as e:
        print(type(e).__name__, e)
try:
    Fraction(1, 0)
except ZeroDivisionError as e:
    print("ZeroDivisionError", e)
try:
    Fraction(float("nan"))
except ValueError as e:
    print("ValueError", e)
try:
    Fraction(float("inf"))
except OverflowError as e:
    print("OverflowError", e)
