# error: local_class_capture_comp_binds.py:4: error: a class inside a function is not supported: its methods read k, which f() binds again
# a comprehension inside the method binds k
def f(k: int) -> list[int]:
    class C:
        def get(self) -> list[int]:
            return [k for k in range(2)] + [k]

    return C().get()


print(f(5), f(6))
