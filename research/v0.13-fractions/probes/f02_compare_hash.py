from fractions import Fraction

h = Fraction(1, 2)
print(h == 0.5, h < 1, h > 0.25, h <= Fraction(2, 4), h != Fraction(1, 3), Fraction(2) == 2)
print(hash(h) == hash(0.5), hash(Fraction(3)) == hash(3), hash(Fraction(-1)) == hash(-1))
print(Fraction(1, 3) < 0.3333333333333333, Fraction(1, 3) > 0.3333333333333333)
print(h < float("inf"), h > float("-inf"), h == float("nan"), h < float("nan"))
s = {Fraction(2), 2, Fraction(4, 2)}
print(len(s), sorted([Fraction(1, 2), Fraction(1, 3), Fraction(-5, 4), Fraction(0)]))
d = {Fraction(1, 2): "half"}
print(d[Fraction(2, 4)], max(Fraction(1, 7), Fraction(1, 8)), min([Fraction(3, 2), Fraction(5, 4)]))
