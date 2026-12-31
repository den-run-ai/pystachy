# error: local_class_capture_augmented.py:6: error: a class inside a function is not supported: its methods read total, which f() does not bind once, unconditionally, before the
# total += 10 after the class statement: CPython's method reads the new value (11 12)
def f(k: int) -> int:
    total = k

    class C:
        def get(self) -> int:
            return total

    c = C()
    total += 10
    return c.get()


print(f(1), f(2))
