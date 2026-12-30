# pystachy: python-int
# The arguments of a call after a promoting int for a 64-bit parameter, evaluated before the
# call narrows it (#2236), are typed by their parameters: an empty display in a conditional
# expression, a boolean operator or an operator, and list(), also by keyword and before a default.
from fixed_put import put, put_opt, put_tag


def pos() -> int:
    return 1


def run(c: bool) -> None:
    n = pos() + 0
    print(put(n, [] if c else [2]), put(n, x=[] if c else [2]))
    print(put_opt(n, None if c else []), put_opt(n, [] or [7]))
    print(put(n, list()), put(n, [] + []), put_tag(n, [] if c else [3]))
    print(put_tag(n, [] if c else [3], tag="u"), put_tag(i=n, x=[] if c else [4]))


run(True)
run(False)
