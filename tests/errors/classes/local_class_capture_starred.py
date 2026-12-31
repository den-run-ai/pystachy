# error: local_class_capture_starred.py:4: error: a class inside a function is not supported: its methods read k, names of the function, and a call C(*...) or C(**...) makes an
# C(*args) would count k among the arguments in its TypeError
def f(k: int, args: list[int]) -> int:
    class C:
        def __init__(self, a: int) -> None:
            self.a = a

        def get(self) -> int:
            return k + self.a

    return C(*args).get()


print(f(1, [2]), f(2, [3]))
