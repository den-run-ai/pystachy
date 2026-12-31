# error: except ... as e is not supported here: the module's global 'e' has another type, so the clause binds a variable of its own, which the generator expression in h would not see
e = "start"
try:
    raise ValueError("boom")
except ValueError as e:
    h = (str(e) + str(i) for i in range(2))
    print("caught", next(h))
