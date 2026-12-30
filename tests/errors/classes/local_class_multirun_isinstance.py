# error: local_class_multirun_isinstance.py:3: error: the result of f() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new class
# f(f()) tests an object of the first call's class against the second call's class C: False
def f(x=None):
    class C:
        pass
    return isinstance(x, C) if x is not None else C()
print(f(f()))
