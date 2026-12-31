# error: local_class_capture_classmethod.py:4: error: a class inside a function is not supported: get() reads k, a name of the function, but is no instance method, whose object
# a class method reads k: no object would hold it
def f(k: int) -> int:
    class C:
        @classmethod
        def get(cls) -> int:
            return k

    return C.get()


print(f(1), f(2))
