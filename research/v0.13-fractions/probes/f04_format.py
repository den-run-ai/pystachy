from fractions import Fraction

f = Fraction(1, 3)
print(str(f), repr(f), str(Fraction(4)), repr(Fraction(-4, 2)))
print(format(f, ".5f"), format(f, "e"), format(f, ".3%"), format(f, "g"), format(Fraction(22, 7), ">12.4f"))
print(format(Fraction(1234567, 100), ",.2f"), format(Fraction(-1, 8), "+.3f"), format(f, ""), format(f, ">10"))
print(f"{f}", f"{f!r}", f"{Fraction(5, 2):.1f}", f"{Fraction(1, 7):.10g}")
