# pystachy: python-int
# Documented deviation (docs/python-int.md#enable-promoting-ints): round() in a module that does not
# opt in keeps the checked 64-bit policy, so a result past 64 bits raises OverflowError there, where
# CPython returns the bigger int; this module's own round() promotes (#1777).
from devmods.python_int_fixed_round import fixed_places, fixed_round

print(round(1e20), round(9223372036854775807, -1))
for x in [2.5, 1e20]:
    try:
        print(fixed_round(x))
    except OverflowError as e:
        print("fixed-width round():", e)
for n in [-2, -1]:
    try:
        print(fixed_places(9223372036854775807, n))
    except OverflowError as e:
        print("fixed-width round(x, n):", e)
