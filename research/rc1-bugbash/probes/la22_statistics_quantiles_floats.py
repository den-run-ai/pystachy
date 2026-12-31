import statistics
print(statistics.quantiles([1.5, 2.5, 3.5, 4.5], n=4))
print(statistics.quantiles([0.1, 0.2, 0.3, 0.4, 0.5], n=5, method="inclusive"))
