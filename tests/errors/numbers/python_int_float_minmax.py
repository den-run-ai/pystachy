# error: python_int_float_minmax.py:6: error: expected int, got float
# pystachy: python-int
# min() and max() of a promoting int and a float are rejected: the int is narrowed to 64 bits
# before the comparison, where CPython compares and returns the whole int
def largest(n: int) -> None:
    print(max(n ** 3, 2.5))


largest(10 ** 7)
