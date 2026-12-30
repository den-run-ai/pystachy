# pystachy: dynamic-any
# A closure tests an Any variable of the function around it, calls a Callable parameter, then
# reads the variable: no function but its owner stores it, and the owner does not run during
# the call, so the test still holds (#2277's Any form: the default IR check warned of the read).
# A probe, compiled with the strict IR check, until the Lean payload check takes the closure's
# ownedcells as the compiler's proofs do: then a differential program (CPython prints 4 -1 and
# 5 -1), which check-lean-corpus would otherwise reject.
from collections.abc import Callable
from typing import Any


def one() -> int:
    return 1


def any_isinstance(n: Any, cb: Callable[[], int]) -> int:
    def g() -> int:
        if isinstance(n, str):
            k = cb()
            return k + len(n)
        return -1

    return g()


def any_lambda(n: Any, cb: Callable[[], int]) -> int:
    g = lambda: cb() + n if isinstance(n, int) else -1
    return g()


print(any_isinstance("abc", one), any_isinstance(3, one))
print(any_lambda(4, one), any_lambda("x", one))
