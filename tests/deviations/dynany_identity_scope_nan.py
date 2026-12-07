# Documented deviation (docs/dynamic-any.md#identity-scope): a number crosses by value between code
# that tracks numeric identity and code that does not, so the identities CPython keeps across that
# boundary are new objects here, and a NaN, which equals nothing, is found only by identity: a NaN
# passed with a list that holds it is not found there, where CPython finds it. Other numbers are
# found by their values. Deliberately no dynamic-any directive: nanlib opts in.
import nanlib

value = float("nan")
print("NaN found", nanlib.contains(value, [value]))
number = int("5000")
print("number found", nanlib.contains(number, [number]))
