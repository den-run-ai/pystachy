import statistics
from fractions import Fraction

data = [Fraction(1, 2), Fraction(1, 3), Fraction(3, 4), Fraction(2, 3)]
print(statistics.median(data), statistics.median_low(data), statistics.median_high(data))
print(statistics.mode([Fraction(1, 2), Fraction(1, 2), Fraction(1, 3)]))
print(sum(data, Fraction(0)), sum(data))
