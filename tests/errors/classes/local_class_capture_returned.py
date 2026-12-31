# error: local_class_capture_returned.py:3: error: the result of f() is not supported: f.<locals>.C is a class inside f(), which may run more than once, making a new class each
# an object that holds k leaves the run that made its class
def f(k: int):
    class C:
        def get(self) -> int:
            return k

    return C()


print(f(1).get(), f(2).get())
