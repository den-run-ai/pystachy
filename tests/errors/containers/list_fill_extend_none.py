# error: list_fill_extend_none.py:6: error: cannot extend a list with None
# (an empty list that extend() of None would type: None is no iterable, and its items are
# no objects' or generators' to take one at a time)
xs = []
try:
    xs.extend(None)
except TypeError as e:
    print("TypeError", e)
xs.append(1)
print(xs)
