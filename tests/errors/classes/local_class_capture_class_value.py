# error: local_class_capture_class_value.py:4: error: a class inside a function is not supported: its methods read k, names of the function, and its class object is used as a
# the class object as a value could make an object without k
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            return k

    maker = C
    return maker().get()


print(f(1), f(2))
