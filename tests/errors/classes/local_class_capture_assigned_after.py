# error: local_class_capture_assigned_after.py:4: error: a class inside a function is not supported: its methods read late, which f() does not bind once, unconditionally, before
# late is bound after the class statement, which CPython's method reads where it runs
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            return late

    late = k * 2
    return C().get()


print(f(1), f(2))
