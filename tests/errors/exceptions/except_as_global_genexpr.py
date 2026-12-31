# error: except ... as e is not supported here: the module's global 'e' has another type, so the clause binds a variable of its own, which the generator expression in g would not see
e = "start"
g = (str(e) + str(i) for i in range(3))
print(next(g))
h = g
g = (str(i) for i in range(1))
g = h
try:
    raise ValueError("boom")
except ValueError as e:
    print("caught", e, list(g))
