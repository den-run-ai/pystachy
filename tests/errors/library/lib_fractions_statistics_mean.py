# error: cannot infer the type of 'types', an empty set so far
# statistics.mean() of Fractions is not compiled, as of floats (lib_statistics_mean.py): _sum() adds
# the data as Fractions, which lib/statistics does not load natively, and keeps their types in a set.
# CPython returns Fraction(9, 16).
from fractions import Fraction
import statistics

print(statistics.mean([Fraction(1, 3), Fraction(3, 4), Fraction(1, 3), Fraction(5, 6)]))
