# error: local_class_multirun_returned.py:3: error: the result of f() is not supported: f.<locals>.P is a class inside f(), which may run more than once, making a new class each
# CPython makes a new class P in each call: it prints False
def f():
    class P:
        pass
    return P()
print(type(f()) is type(f()))
