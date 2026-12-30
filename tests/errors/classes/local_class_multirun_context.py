# error: local_class_multirun_context.py:15: error: the attributes of an exception (e.__context__) are not supported; str(e) and repr(e) are
# __context__ would show the E object of each call's class (False); it is an error while __context__ is
def f() -> None:
    class E(Exception):
        pass
    try:
        raise E("x")
    except E:
        raise ValueError("v")
errs = []
for i in range(2):
    try:
        f()
    except ValueError as v:
        errs.append(v.__context__)
print(type(errs[0]) is type(errs[1]))
