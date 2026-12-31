# error: local_class_multirun_reraise.py:4: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and the except clause
# the except clause raises E again: it leaves the call, and the caller sees two classes, False
def f() -> None:
    class E(Exception):
        pass
    try:
        raise E("x")
    except E:
        raise
errs = []
for i in range(2):
    try:
        f()
    except Exception as e:
        errs.append(e)
print(type(errs[0]) is type(errs[1]))
