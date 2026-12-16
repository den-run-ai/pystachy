# The expression p.f performs the lookup even when no call follows it.
from typing import Callable, Protocol


class P(Protocol):
    def f(self) -> int: ...


def one() -> int:
    print("called")
    return 1


class Getter:
    @property
    def f(self) -> Callable[[], int]:
        print("getter")
        return one


class Hook:
    def __getattr__(self, name: str) -> Callable[[], int]:
        print("lookup", name)
        return one


class Raises:
    @property
    def f(self) -> Callable[[], int]:
        print("raises")
        raise ValueError("failed")


class Method:
    def f(self) -> int:
        return one()


def read(p: P) -> None:
    try:
        saved = p.f
        print("done")
    except ValueError as e:
        print(e)


read(Getter())
read(Hook())
read(Raises())
read(Method())
