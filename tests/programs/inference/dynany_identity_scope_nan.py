# Every module of a program that uses dynamic Any tracks numeric identity
# (docs/dynamic-any.md#identity-scope): a number keeps its object across modules, as in CPython.
# No dynamic-any directive: nanlib opts in. A NaN, which equals nothing, is found only by
# identity: a NaN passed with a list that holds it is found there. Other numbers are found by
# their values.
import nanlib

value = float("nan")
print("NaN found", nanlib.contains(value, [value]))
number = int("5000")
print("number found", nanlib.contains(number, [number]))
