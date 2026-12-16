from typing import Protocol


class P(Protocol):
    pass


class A:
    pass


class B(A):
    pass


class C:
    pass


def check(p: P, A: type[A]) -> bool:
    return isinstance(p, A)  # the parameter A may hold B


def through_base(a: A, kind: type[A]) -> bool:
    return check(a, kind)


def other(p: P, kind: type[C]) -> bool:
    return isinstance(p, kind)


def local(p: P, flag: bool) -> bool:
    if flag:
        kind = A
    return isinstance(p, kind)


def optional(p: P | None, kind: type[A]) -> bool:
    return isinstance(p, kind)


print(check(A(), A), check(A(), B))
print(check(B(), A), check(B(), B), check(C(), A))
print(through_base(A(), B), through_base(B(), B))
print(other(C(), C), other(B(), C), check([1], A))
print(local(B(), True), optional(None, A), optional(B(), A))
try:
    print(local(B(), False))
except UnboundLocalError as err:
    print(err)
