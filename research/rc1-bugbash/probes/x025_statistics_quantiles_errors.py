import statistics
try:
    statistics.quantiles([1, 2], n=0)
except statistics.StatisticsError as e:
    print("StatisticsError", e)
try:
    statistics.quantiles([1], n=4)
except statistics.StatisticsError as e:
    print("StatisticsError", e)
