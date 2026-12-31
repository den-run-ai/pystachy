# error: local_class_capture_rebound.py:6: error: a class inside a function is not supported: its methods read n, which f() does not bind once, unconditionally, before the class
# n is rebound after the class statement: CPython's method reads the new value (2 3)
def f(k: int) -> int:
    n = k

    class C:
        def get(self) -> int:
            return n

    c = C()
    n = k + 1
    return c.get()


print(f(1), f(2))
