# error: local_class_multirun_generator_method.py:3: error: the result of f() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new
# the generator a method returns yields the object of each call's class: False
def f():
    class C:
        def __init__(self) -> None:
            self.k = 1
        def items(self):
            yield self
    return C().items()
print(type(next(f())) is type(next(f())))
