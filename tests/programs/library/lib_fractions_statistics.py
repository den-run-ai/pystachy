# lib/statistics with Fraction data: natively statistics does not import fractions (lib/fractions
# compiles only for programs that import it), and the order-based functions need none of it, so
# they return the Fraction items or their midpoints, as CPython's do; median_grouped() returns a
# float. mean() and the other sums are compile-time errors
# (tests/errors/library/lib_fractions_statistics_mean.py).
from fractions import Fraction
import statistics

data = [Fraction(1, 3), Fraction(3, 4), Fraction(1, 3), Fraction(5, 6)]
print(repr(statistics.median(data)), repr(statistics.median(data[:3])))
print(repr(statistics.median_low(data)), repr(statistics.median_high(data)), repr(statistics.median_grouped(data)))
print(repr(statistics.mode(data)), repr(statistics.multimode(data)))
print(repr(statistics.quantiles(data)), repr(statistics.quantiles(data, n=3, method="inclusive")))
