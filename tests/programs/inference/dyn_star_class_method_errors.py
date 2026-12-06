# pystachy: dynamic-any
# A class held in Any binds unpacked arguments of its static and class methods after evaluating
# them, with CPython's TypeErrors (a class method's count includes cls), and calls a fitting one.
from typing import Any


def note(x: int) -> int:
    print("arg", x)
    return x


class K:
    @classmethod
    def make(cls, a: int, b: int) -> int:
        return a * 10 + b

    @staticmethod
    def one(a: int) -> int:
        return a

    def inst(self, a: int) -> int:
        return a


k: Any = K
for call in range(5):
    try:
        if call == 0:
            print(k.make(*[note(1)]))
        elif call == 1:
            print(k.make(1, 2, *[note(3)]))
        elif call == 2:
            print(k.one(**{"b": note(4)}))
        elif call == 3:
            print(k.make(*(5,), a=note(6)))
        else:
            print(k.one(*(), **{"a": note(7)}))
    except TypeError as e:
        print("TypeError:", e)
