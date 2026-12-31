# What a module's except clause that binds a global of another type leaves as it was: a generator
# expression consumed in place, before the clause or in it; a stored one that has finished before
# it; a lambda called before the clause, or after it (CPython's NameError), also one defined in
# the clause, or one the clause stores under another name or in a list without calling it; a
# global bound again; a generator of another global; and a generator under a name that a
# statement before the try binds to another one, which the clause runs. Compare
# except_as_global_genexpr.py and
# tests/errors/exceptions/except_as_global_*.py.
from collections.abc import Callable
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

x = 5
fx = lambda: x + 1
cbs: list[Callable[[], int]] = []
try:
    raise ValueError("a")
except ValueError as x:
    gx = fx
    cbs.append(fx)
    print("failed:", x)
print(len(cbs))
try:
    print(gx())
except NameError as err:
    print("NameError", err)

w = 1
gw = (w for _ in range(1))
gw = (42 for _ in range(1))
try:
    raise ValueError("w")
except ValueError as w:
    print(next(gw))
