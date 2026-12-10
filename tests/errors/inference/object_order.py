# error: object_order.py:5: error: the comparison < of a value annotated object is not supported where no module opts in to dynamic Any
# Ordering is not among object's operations; CPython prints True
x: object = 1
y: object = 2
print(x < y)
