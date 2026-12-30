# error: local_class_multirun_raise_name.py:7: error: f.<locals>.E as a value of BaseException is not supported: f.<locals>.E is a class inside f(), which may run more than once,
# raise x of an object of each call's class E: the caller sees two classes, False
def f() -> None:
    class E(Exception):
        pass
    x = E("x")
    raise x
errs = []
for i in range(2):
    try:
        f()
    except Exception as e:
        errs.append(e)
print(type(errs[0]) is type(errs[1]))
