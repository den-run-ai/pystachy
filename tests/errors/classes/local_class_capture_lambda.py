# error: local_class_capture_lambda.py:4: error: a class inside a function is not supported: get() reads k, a name of the function, inside a function or lambda, or where a
# a lambda inside the method reads k, where the object is not known
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            g = lambda: k
            return g()

    return C().get()


print(f(1), f(2))
