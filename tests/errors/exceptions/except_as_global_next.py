# error: except ... as e is not supported here: the module's global 'e' has another type, so the clause binds a variable of its own, which the generator expression would not see
e = "start"
try:
    raise ValueError("boom")
except ValueError as e:
    print("caught", next(str(e) + str(i) for i in range(2)))
