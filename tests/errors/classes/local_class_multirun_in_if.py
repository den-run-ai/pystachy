# error: local_class_multirun_in_if.py:5: error: a class inside a function is not supported: its statement is inside an if statement of f(), which may run it more than once or
# a class statement in an if statement runs only where its branch does
def f(x: int) -> str:
    if x > 0:
        class A:
            pass
        return A.__name__
    else:
        class B:
            pass
        return B.__name__
print(f(1), f(-1))
