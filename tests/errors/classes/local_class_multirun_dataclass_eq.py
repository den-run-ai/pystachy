# error: local_class_multirun_dataclass_eq.py:4: error: the result of f() is not supported: f.<locals>.P is a class inside f(), which may run more than once, making a new class
# a dataclass's __eq__ compares classes: objects of two calls' classes are not equal (False)
from dataclasses import dataclass
def f(v: int):
    @dataclass
    class P:
        x: int
    return P(v)
print(f(1) == f(1))
