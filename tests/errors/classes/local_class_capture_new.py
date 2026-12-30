# error: local_class_capture_new.py:4: error: a class inside a function is not supported: its methods read k, names of the function, and it defines __new__() otherwise than an
# __new__ would take k among its arguments
def f(k: int) -> int:
    class C:
        def __new__(cls):
            return super().__new__(cls)

        def get(self) -> int:
            return k

    return C().get()


print(f(1), f(2))
