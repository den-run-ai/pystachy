# error: local_class_multirun_method_raise.py:4: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and a function or
# a method of the class raises it, where no try of the function may catch it
def f():
    class E(Exception):
        def boom(self) -> None:
            raise E("again")
    try:
        E("x").boom()
    except E as e:
        return 1
print(f(), f())
