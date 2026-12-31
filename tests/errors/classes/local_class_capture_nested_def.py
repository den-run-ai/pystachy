# error: local_class_capture_nested_def.py:4: error: a class inside a function is not supported: get() reads k, a name of the function, inside a function or lambda, or where a
# a function inside the method reads k, where the object is not known
def f(k: int) -> int:
    class C:
        def get(self) -> int:
            def inner() -> int:
                return k
            return inner()

    return C().get()


print(f(1), f(2))
