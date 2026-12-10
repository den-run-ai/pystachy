# error: object_is_numbers.py:6: error: 'is' of a value annotated object and another such value is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there
# Two boxes of one int are not one object there, so CPython's True could print False
n = 7
a: object = n
b: object = n
print(a is b)
