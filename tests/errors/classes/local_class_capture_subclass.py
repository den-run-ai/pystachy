# error: local_class_capture_subclass.py:4: error: a class inside a function is not supported: its methods read k, names of the function, and class D derives from it
# a class deriving from C would make objects without k
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            return k

    class D(C):
        pass

    return D().get()


print(f(1), f(2))
