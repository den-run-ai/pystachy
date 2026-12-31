# error: local_class_capture_global_method.py:7: error: a class inside a function is not supported: glob() reads k, a name of the function, inside a function or lambda, or where
# glob() declares k global, so it reads the module's k (CPython: [1, 100] [2, 100])
k = 100


def f(k: int) -> list[int]:
    class C:
        def get(self) -> int:
            return k

        def glob(self) -> int:
            global k
            return k

    c = C()
    return [c.get(), c.glob()]


print(f(1), f(2))
