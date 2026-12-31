import statistics
print(statistics.quantiles([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], n=4))
print(statistics.quantiles([10, 20, 30], n=2, method="inclusive"))
print(statistics.median([3, 1, 2]), statistics.mean([1, 2, 3, 4]))
