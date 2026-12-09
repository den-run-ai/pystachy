# Deliberately no dynamic-any directive: callablevalues opts in and gives this module Callables
# held in Any. This module compares the exact types of their boxes (reflection.py's
# refl_dyn_type_cmp): a Callable's is the type of what it was made from, a function, a bound
# method, a builtin, a class or a builtin type's method read through it, as CPython's (#1922).
import callablevalues

v = callablevalues.values()
for k in v:
    x = v[k]
    print(k, type(x).__name__, type(x).__qualname__, type(x).__module__)
for a in v:
    print(a, [b for b in v if type(v[a]) is type(v[b])], [b for b in v if type(v[a]) != type(v[b])][:2])
print(type(v["function"]) is int, type(v["int"]) is int, type(v["len"]) == type(None), type(v["method"]) is not str)
