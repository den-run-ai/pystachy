# error: items_union_dict_value.py:5: error: expected int, got float: 'totals' holds int values; annotate it with their union (totals: dict[str, int | float] = ...)
# (get()'s default 0 types the values int; the sum stored back is a float)
totals = {}
for k, v in [("a", 1.5), ("b", 2.0)]:
    totals[k] = totals.get(k, 0) + v
print(totals)
