# error: empty_never_filled_concat.py:5: error: cannot infer the type of 'xs', an empty list so far: annotate it (xs: list[T] = [])
# xs + [] needs what xs holds: no guess
def f() -> None:
    xs = []
    print(xs + [])


f()
