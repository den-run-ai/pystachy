# error: object_is_int.py:5: error: 'is' of a value annotated object and int is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there
# CPython prints True: the variable holds the int object itself
n = 1000
a: object = n
print(a is n)
