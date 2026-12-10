# error: object_len.py:4: error: len() of a value annotated object is not supported where no module opts in to dynamic Any
# CPython prints 2
xs: object = [1, 2]
print(len(xs))
