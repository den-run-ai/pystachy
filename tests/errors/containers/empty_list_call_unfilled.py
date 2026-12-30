# error: empty_list_call_unfilled.py:4: error: cannot infer the type of 'xs', an empty list so far: annotate it (xs: list[T] = [])
# list() makes an empty list, which nothing fills here
xs = list()
print(xs)
