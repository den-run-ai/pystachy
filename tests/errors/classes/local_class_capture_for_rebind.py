# error: local_class_capture_for_rebind.py:6: error: a class inside a function is not supported: its methods read n, which f() does not bind once, unconditionally, before the
# a for loop rebinds n after the class statement: CPython's method reads 2
def f(k: int) -> int:
    n = k

    class C:
        def get(self) -> int:
            return n

    c = C()
    for n in range(3):
        pass
    return c.get()


print(f(1), f(2))
