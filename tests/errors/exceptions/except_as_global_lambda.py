# error: except ... as e is not supported here: the module's global 'e' has another type, so the clause binds a variable of its own, which f() would not see
e = "start"
f = lambda: str(e) + "!"
print(f())
try:
    raise ValueError("boom")
except ValueError as e:
    print("caught", f())
