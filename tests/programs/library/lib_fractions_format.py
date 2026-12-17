# format() of a Fraction: the general form (fill, alignment, sign, #, width, thousands) and the
# float presentation types e, E, f, F, g, G and %, with CPython's rounding and errors.
from fractions import Fraction

f = Fraction(-1234567, 1000)
g = Fraction(2, 3)
print(format(g, ""), format(g, "10"), format(g, "<10"), format(g, "^10"), format(g, "*>+12"), format(Fraction(3), "#"))
print(format(Fraction(10**10, 3), ","), format(Fraction(10**10, 3), "_"), format(f, "=+15"), format(f, " "))
print(format(g, ".3f"), format(f, ".2f"), format(f, ",.2f"), format(f, "015,.2f"), format(g, "%"), format(g, ".1%"))
print(format(g, "e"), format(f, ".3E"), format(g, "g"), format(Fraction(1, 10**7), "g"), format(Fraction(10**15, 7), "G"))
print(format(Fraction(-1, 10**9), "z.2f"), format(Fraction(-1, 10**9), ".2f"), format(Fraction(5, 2), ".0f"), format(Fraction(7, 2), ".0f"))
print(format(Fraction(1, 3), "#.0f"), format(Fraction(1, 3), "#g"), format(Fraction(0), "e"), format(Fraction(0), "g"))
print(format(Fraction(1, 8), "F"), format(Fraction(-1, 8), "+.1e"), format(Fraction(999999, 10), ".3g"), format(Fraction(1), "_^9.2%"))
print(f"{g:>12.4f}|{f:^20.3e}|{g!r}|{g!s}|{g}|{f:010.1f}")
for spec in ("x", ".2", "0=10.2f", "<010.2f", "10.2d"):
    try:
        print(format(g, spec))
    except ValueError as e:
        print("ValueError", e)
