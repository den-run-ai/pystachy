# error: local_class_capture_dataclass.py:8: error: a class inside a function is not supported: its methods read k, names of the function, and it has decorator @dataclass
# a dataclass makes its own __init__, which would not take k
from dataclasses import dataclass


def f(k: int) -> int:
    @dataclass
    class P:
        x: int

        def get(self) -> int:
            return self.x + k

    return P(1).get()


print(f(1), f(2))
