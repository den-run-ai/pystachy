# Discarded reads still perform the lookup even for a non-callable member.
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


class C:
    @property
    def f(self) -> int:
        print("getter")
        return 0


class Hook:
    def __getattr__(self, name: str) -> None:
        print("lookup", name)


def discard(p: P) -> None:
    p.f
    saved = p.f
    alias = saved
    print("done")


def one() -> int:
    return 1


class CallableGetter:
    @property
    def f(self) -> Callable[[], int]:
        print("callable getter")
        return one


class Q(Protocol):
    def f(self) -> int: ...


def observe(q: Q) -> None:
    saved = q.f
    print(callable(saved), bool(saved), saved is None)


discard(C())
discard(Hook())
observe(CallableGetter())
