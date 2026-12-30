# What a module's except clause that binds a global of another type leaves as it was: a generator
# expression consumed in place, before the clause or in it; a stored one that has finished before
# it; a lambda called before the clause, or after it (CPython's NameError), also one defined in
# the clause; a global bound again; and a generator of another global. Compare
# except_as_global_genexpr.py and tests/errors/exceptions/except_as_global_*.py.
a = "start"
print(list(a + str(i) for i in range(2)))
done = (a + str(i) for i in range(2))
print(list(done))
f = lambda: a + "!"
other = "keep"
g = (other + str(i) for i in range(3))
print(next(g))
try:
    print(f())
    raise ValueError("boom")
except ValueError as a:
    print("caught", a, list(str(a) + str(i) for i in range(2)), "-".join(str(a) for _ in range(2)))
    late = lambda: str(a) + "?"
print(list(done), list(g))
try:
    print(f())
except NameError as err:
    print("NameError", err)
try:
    print(late())
except NameError as err:
    print("NameError", err)
a = "again"
print(list(a + str(i) for i in range(2)), f())
