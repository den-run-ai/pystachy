# A truth test, str(), repr() and a call without arguments through a protocol whose
# implementation defines __getattr__: the truth test and str() run the builtin operations, which
# CPython looks up on the class and so never ask __getattr__ (an operator method is not rejected
# for it, protocol_callable_args.py), and the call reads the method it defines
from typing import Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    def f(self) -> int:
        return 1

    def __getattr__(self, name: str) -> int:
        print("getattr", name)
        return 0

    def __repr__(self) -> str:
        return "C()"


def check(p: P) -> None:
    if p:
        print("true", p.f())
    print(p, str(p), [p])


check(C())
