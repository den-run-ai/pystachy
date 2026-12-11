# must keep compiling: classes named at module level, in functions, local classes, closures, tuples
from typing import Protocol


class P(Protocol):
    def m(self) -> int: ...


class A:
    def m(self) -> int:
        return 1


class B(A):
    def m(self) -> int:
        return 2


class C:
    def m(self) -> int:
        return 3


def kind(p: P) -> str:
    if isinstance(p, B):
        return "B" + str(p.m())
    if isinstance(p, (A, C)):
        return "AC"
    return "?"


def outer(p: P) -> str:
    class Local:
        def m(self) -> int:
            return 9

    def inner(q: P) -> bool:
        return isinstance(q, A)

    loc: P = Local()
    return str(inner(p)) + str(isinstance(loc, Local)) + str(isinstance(p, Local)) + str(isinstance(loc, A | C))


ps: list[P] = [A(), B(), C()]
print([kind(p) for p in ps], outer(ps[1]), isinstance(ps[0], A), isinstance(ps[2], A))
for p in ps:
    print(isinstance(p, B), isinstance(p, object))
