# error: empty_tuple_target_unfilled.py:5: error: cannot infer the type of 'b', an empty list so far: annotate it (b: list[T] = [])
# each target of a, b = [], [] needs its own fill
a, b = [], []
a.append(1)
print(a, b)
