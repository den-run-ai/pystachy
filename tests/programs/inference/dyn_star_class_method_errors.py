# pystachy: dynamic-any
# A class held in Any binds packs held in Any to its static and class methods after evaluating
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
def pack(xs: list[Any]) -> Any:
    return xs


def named(d: dict[Any, Any]) -> Any:
    return d


for call in range(5):
    try:
        if call == 0:
            print(k.make(*pack([note(1)])))
        elif call == 1:
            print(k.make(1, 2, *pack([note(3)])))
        elif call == 2:
            print(k.one(**named({"b": note(4)})))
        elif call == 3:
            print(k.make(*pack([5]), **named({"a": note(6)})))
        else:
            print(k.one(*pack([]), **named({"a": note(7)})))
    except TypeError as e:
        print("TypeError:", e)
