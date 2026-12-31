import math, statistics

def f():
    xs = [1, 2]
    xs.append(0.5)
    print(math.fsum(xs), statistics.mean(xs), statistics.median(xs), sum(xs, 0.0), sum(xs, 10))

f()
