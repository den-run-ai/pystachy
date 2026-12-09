# pystachy: static
# error: object_static.py:5: error: this module is marked '# pystachy: static', which holds no Any value
# A variable annotated object holds a Dyn box, which a static module does not hold; CPython
# prints 5
x: object = 5
print(x)
