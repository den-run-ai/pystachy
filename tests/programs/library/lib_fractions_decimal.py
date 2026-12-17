# pystachy: python-int
# Fractions of Decimals (lib/decimal.py's), which the constructor and from_decimal() convert
# exactly; fractions itself does not import decimal.
from decimal import Decimal
from fractions import Fraction

print(Fraction(Decimal("1.47")), Fraction(Decimal("-0.000125")), Fraction(Decimal("12E3")), Fraction(Decimal("1e-30")))
print(Fraction.from_decimal(Decimal("3.25")), Fraction.from_decimal(7), Fraction.from_decimal(Decimal("-0")))
print(Fraction(Decimal("0.1")) == Fraction(1, 10), Fraction(Decimal("0.1")) == Fraction(0.1))
for text in ("NaN", "-Infinity"):
    try:
        print(Fraction(Decimal(text)))
    except (ValueError, OverflowError) as e:
        print(type(e).__name__, e)
