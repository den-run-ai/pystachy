# error: local_class_capture_del.py:6: error: a class inside a function is not supported: its methods read n, which f() does not bind once, unconditionally, before the class
# del n unbinds it after the class statement
def f(k: int) -> int:
    n = k

    class C:
        def get(self) -> int:
            return n

    c = C()
    r = c.get()
    del n
    return r


print(f(1), f(2))
