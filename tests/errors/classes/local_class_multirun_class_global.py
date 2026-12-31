# error: local_class_multirun_class_global.py:5: error: a class inside a function is not supported: a class attribute whose value is no literal constant, which each run of the
# the class attribute takes LIMIT as each call runs the class statement: CPython prints 1, then 2
LIMIT = 1
def f() -> int:
    class C:
        limit = LIMIT
    return C.limit
print(f())
LIMIT = 2
print(f())
