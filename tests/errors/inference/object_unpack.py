# error: object_unpack.py:4: error: unpacking of a value annotated object is not supported where no module opts in to dynamic Any
# CPython prints 1 2
p: object = (1, 2)
a, b = p
print(a, b)
