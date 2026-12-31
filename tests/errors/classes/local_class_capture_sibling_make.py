# error: local_class_capture_sibling_make.py:4: error: a class inside a function is not supported: a method of class D makes an object of it, which would not take the function's
# another class's method would make an object without k
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            return k

    class D:
        def make(self) -> C:
            return C()

    return D().make().get()


print(f(1), f(2))
