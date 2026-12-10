# explicit p.__bool__(): the object's own method, AttributeError where its class has none;
# bool(p) and truth tests keep their fallbacks
from typing import Protocol


class P(Protocol):
    def __bool__(self) -> bool: ...
    def __len__(self) -> int: ...


class Q(Protocol):
    def __len__(self) -> int: ...


class L:
    def __len__(self) -> int:
        return 0


class N:
    def __len__(self) -> int:
        return 3

    def __bool__(self) -> bool:
        print("N.bool")
        return False


class N2(N):
    pass


class N3(N):
    def __bool__(self) -> bool:
        return True


def check(p: P) -> None:
    try:
        print(p.__bool__())
    except AttributeError as e:
        print("AttributeError", e)
    print(bool(p), p.__len__(), "t" if p else "f", not p)


def check_q(q: Q) -> None:
    try:
        print(q.__bool__())
    except AttributeError as e:
        print("AttributeError", e)
    print(bool(q))


n: N = N3()
ps: list[P] = [L(), N(), N2(), N3(), n, [1], "", {"a": 1}, (1, 2), range(0)]
for p in ps:
    check(p)
qs: list[Q] = [L(), N(), [0][:0], "ab"]
for q in qs:
    check_q(q)
