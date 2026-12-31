# error: local_class_multirun_uncaught.py:4: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and no try of the
# an exception of each call's class E leaves the call: the caller sees two classes, False
def f() -> None:
    class E(Exception):
        pass
    raise E("x")
errs = []
for i in range(2):
    try:
        f()
    except Exception as e:
        errs.append(e)
print(type(errs[0]) is type(errs[1]))
