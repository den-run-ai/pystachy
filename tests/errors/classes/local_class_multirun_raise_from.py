# error: local_class_multirun_raise_from.py:9: error: f.<locals>.E as a value of BaseException is not supported: f.<locals>.E is a class inside f(), which may run more than once,
# the ValueError's __cause__ is an object of each call's class E: False
def f() -> None:
    class E(Exception):
        pass
    try:
        raise E("x")
    except E as e:
        raise ValueError("v") from e
errs = []
for i in range(2):
    try:
        f()
    except ValueError as v:
        errs.append(v.__cause__)
print(type(errs[0]) is type(errs[1]))
