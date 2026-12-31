import statistics
data = [1, 3, 5, 7, 9, 11]
for n in (2, 3, 4, 10):
    print(n, statistics.quantiles(data, n=n), statistics.quantiles(data, n=n, method="inclusive"))
