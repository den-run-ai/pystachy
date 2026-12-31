# error: int_for_float_defaults_two.py:4: error: expected int, got float (compiling clamp(float, int, int) for the call at tests/errors/numbers/int_for_float_defaults_two.py:8, which leaves out the float parameters lo and hi, whose
# two int defaults of float parameters, one of which then takes a float (CPython: 0.7)
def clamp(x: float, lo: float = 0, hi: float = 1) -> float:
    lo += 0.5
    return max(lo, min(hi, x))


print(clamp(0.7))
