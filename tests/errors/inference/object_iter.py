# error: object_iter.py:4: error: iteration of a value annotated object is not supported where no module opts in to dynamic Any
# CPython prints 1 and 2
xs: object = [1, 2]
for e in xs:
    print(e)
