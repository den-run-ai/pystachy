from fractions import Fraction

a = Fraction(1, 3)
b = Fraction(1, 6)
print(a + b, a - b, a * b, a / b, a // b, a % b, divmod(a, b))
print(a + 1, 1 + a, a - 2, 2 - a, a * 3, 3 * a, a / 4, 4 / a)
print(a ** 2, a ** -2, Fraction(4, 9) ** Fraction(1, 2), 2 ** Fraction(2))
print(a + 0.5, 0.5 + a, a * 1.5, -a, +a, abs(-a))
print(divmod(Fraction(7, 2), 2), divmod(7, Fraction(2, 3)), Fraction(-7, 2) // 2, Fraction(-7, 2) % 2)
x = Fraction(0)
for i in range(1, 30):
    x += Fraction(1, i * (i + 1))
print(x, x.numerator, x.denominator)
