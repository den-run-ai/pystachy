# error: object_id.py:4: error: id() of a value annotated object is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there
# CPython prints True
a: object = 3.5
print(id(a) == id(a))
