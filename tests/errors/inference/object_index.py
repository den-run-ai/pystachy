# error: object_index.py:4: error: a subscript of a value annotated object is not supported where no module opts in to dynamic Any
# CPython prints 1
xs: object = [1, 2]
print(xs[0])
