# error: object_is_tuple.py:5: error: 'is' of a value annotated object and tuple[int,str] is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there
# The tuple becomes a box of its own where object storage takes it; CPython prints True
t = (1, "a")
o: object = t
print(o is t)
