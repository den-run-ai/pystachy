# error: object_arith.py:4: error: the operator + of a value annotated object is not supported where no module opts in to dynamic Any: narrow a local that holds it with isinstance() first
# A type checker rejects + on object as well; CPython prints 6
x: object = 5
print(x + 1)
