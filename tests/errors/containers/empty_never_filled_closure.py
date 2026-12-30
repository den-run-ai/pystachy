# error: empty_never_filled_closure.py:4: error: cannot infer the type of 'xs', an empty list so far: annotate it (xs: list[T] = [])
# a function reads the global: no guess
xs = []
print(xs)


def show() -> None:
    print(xs)


show()
