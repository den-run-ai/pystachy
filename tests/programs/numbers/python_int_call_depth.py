# pystachy: python-int
# Calls nested 24 deep in their first arguments, for a 64-bit parameter of a module that does not
# opt in and as a method's index, compile in time linear in their depth: each call's arguments are
# looked at once (#2236), not again in each look at the call around it.
from fixed_put import add


def one() -> int:
    return 1


def where(n: int) -> int:
    return n


def run(n: int) -> int:
    return add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(n, one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one()), one())


def ops(n: int) -> int:
    return add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(add(n + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one()) + 0, one())


xs: list[int] = [7]
xs.insert(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(where(1 << 3)))))))))))))))))))))))), one())
print(run(5), ops(5), xs)
