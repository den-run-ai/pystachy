# A stored generator expression of module code reads a global when the generator runs: after an
# except clause that binds the global, which unbinds it, CPython's NameError, whether the clause
# binds an exception of another type than the global's (a variable of its own) or of its type
# (the global itself). Each read the global's value from before the clause.
e = "start"
g = (e + str(i) for i in range(3))
print(next(g))
try:
    raise ValueError("boom")
except ValueError as e:
    print("caught", e)
try:
    print(list(g))
except NameError as err:
    print("NameError", err)

k: Exception = KeyError("k")
h = (type(k).__name__ + str(i) for i in range(3))
print(next(h))
try:
    raise ValueError("boom")
except ValueError as k:
    print("caught", k)
try:
    print(list(h))
except NameError as err:
    print("NameError", err)
