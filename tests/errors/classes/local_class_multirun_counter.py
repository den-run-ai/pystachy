# error: local_class_multirun_counter.py:4: error: a class inside a function is not supported: f() may run more than once, making a new class each time, and its code stores an
# each call's class has its own count: CPython prints 1 1
def f() -> int:
    class C:
        count = 0
    C.count += 1
    return C.count
print(f(), f())
