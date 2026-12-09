# error: object_call.py:8: error: a call of a value annotated object is not supported where no module opts in to dynamic Any
# callable() is supported, the call is not; CPython prints 4
def f() -> int:
    return 4


g: object = f
print(g())
