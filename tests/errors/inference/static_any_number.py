# error: static_any_number.py:7: error: this module is marked '# pystachy: static', which holds no Any value: a value of type int would be boxed as one here
# pystachy: static
# The number already has an identity companion. Passing it to keep still converts it to Any.
import scopelib

value = 1234
scopelib.keep(value)
