# error: local_class_multirun_genexpr.py:8: error: a parameter of <genexpr>() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new
# the generator expression returned by each call yields that call's class: False
def f():
    class C:
        def __init__(self, v: int) -> None:
            self.v = v
    items = [C(1), C(2)]
    return (type(c) for c in items)
a = list(f())
b = list(f())
print(a[0] is b[0])
