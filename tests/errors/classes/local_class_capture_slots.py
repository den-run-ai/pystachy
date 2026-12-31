# error: local_class_capture_slots.py:4: error: a class inside a function is not supported: its methods read k, names of the function, and its __slots__ leave no room for the
# its __slots__ leave no room for the hidden fields that would hold k (CPython: 3 4)
def f(k: int) -> int:
    class P:
        __slots__ = ("v",)

        def __init__(self, v: int) -> None:
            self.v = v

        def get(self) -> int:
            return self.v + k

    return P(1).get()


print(f(2), f(3))
