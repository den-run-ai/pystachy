# error: local_class_multirun_closure.py:7: error: the result of f.<locals>.inner() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a
# the closure returned by each call holds an object of that call's class: False
def f():
    class C:
        pass
    c = C()
    def inner():
        return c
    return inner
print(type(f()()) is type(f()()))
