# pystachy: python-int
# round(x) of a float in a module that opts in (docs/python-int.md): the nearest int, halfway cases
# to the even one, past 64 bits too, exactly as int() converts a whole float (#1777); NaN and the
# infinities raise CPython's errors. The floats are read at run time (python_int_round_float.in),
# so that nothing folds a call: ties, signed zeros, both sides of 2**52, 2**53, 2**63 and 2**64,
# and the ends of the float range.
import sys


def rounded(x: float):
    return round(x)  # (the inferred result: a promoting int)


def described(x: float) -> str:
    try:
        r = rounded(x)
    except (ValueError, OverflowError) as e:
        return f"{type(e).__name__}: {e}"
    return f"{r} {round(x, None) == r} {r - 1} {r == x} {type(r).__name__}"


for line in sys.stdin.read().split():
    print(line, described(float(line)))
