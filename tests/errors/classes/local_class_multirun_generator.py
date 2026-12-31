# error: local_class_multirun_generator.py:4: error: a class inside a function is not supported: g() is no function that runs at most once, whose one call (outside loops,
# two generators run at once, each with its own class: CPython prints False
def g():
    class C:
        pass
    yield C()
a = g()
b = g()
print(type(next(a)) is type(next(b)))
