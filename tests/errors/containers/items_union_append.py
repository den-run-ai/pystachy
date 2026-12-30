# error: items_union_append.py:5: error: expected int, got float: 'result' holds int items; annotate it with their union (result: list[int | float] = ...)
# (an empty list that its first append typed list[int], given a float: the annotation that holds both)
result = []
result.append(1)
result.append(2.5)
print(result)
