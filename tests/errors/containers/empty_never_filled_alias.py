# error: empty_never_filled_alias.py:5: error: cannot infer the type of 'ys', an empty list so far: annotate it (xs: list[T] = [])
# an alias may be filled, or read as what it holds: no guess
xs = []
ys = xs
print(ys)
