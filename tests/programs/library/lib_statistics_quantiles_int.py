# statistics.quantiles() of ints (CPython's module, adapted: lib/statistics.py): the floats it
# interpolates between two or more data points, with both methods, and the n - 1 copies of a
# single data point, ints as CPython returns them; and quantiles() of floats, a list[float]
import statistics

print(statistics.quantiles([1, 3, 2, 4], n=4), statistics.quantiles([5]), statistics.quantiles([5], n=2))
print(statistics.quantiles([1, 2, 3, 4, 5], n=4, method='inclusive'), statistics.quantiles((7, 3), n=2))
print(statistics.quantiles(range(1, 11), n=5), statistics.quantiles([10, 20, 30], n=3)[1] * 2.0)
cuts: list[float] = statistics.quantiles([1.0, 2.0, 3.0, 4.0])
print(cuts, cuts[0] + 1.0, statistics.quantiles([2.5]))
