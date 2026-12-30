# error: empty_never_filled_passed.py:8: error: cannot infer the type of 'xs', an empty list so far: annotate it (xs: list[T] = [])
# passed to a function, which may depend on what it holds: no guess
def first(v: list[int]) -> str:
    return "none" if len(v) == 0 else str(v[0])


xs = []
print(xs)
print(first(xs))
