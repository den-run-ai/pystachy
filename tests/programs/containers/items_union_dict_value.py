# get()'s default 0 types the values int; the sum stored back is a float: the dict holds both
totals = {}
for k, v in [("a", 1.5), ("b", 2.0)]:
    totals[k] = totals.get(k, 0) + v
print(totals)
