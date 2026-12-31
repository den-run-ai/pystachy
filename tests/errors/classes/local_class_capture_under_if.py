# error: local_class_capture_under_if.py:9: error: a class inside a function is not supported: its methods read n, which f() does not bind once, unconditionally, before the class
# n is assigned under an if: no one assignment before the class statement gives it
def f(k: int) -> int:
    if k > 1:
        n = k
    else:
        n = 0

    class C:
        def get(self) -> int:
            return n

    return C().get()


print(f(1), f(2))
