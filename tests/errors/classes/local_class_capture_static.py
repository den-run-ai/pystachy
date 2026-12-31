# error: local_class_capture_static.py:4: error: a class inside a function is not supported: get() reads k, a name of the function, but is no instance method, whose object would
# a static method reads k: no object would hold it
def f(k: int) -> int:
    class C:
        @staticmethod
        def get() -> int:
            return k

    return C.get()


print(f(1), f(2))
