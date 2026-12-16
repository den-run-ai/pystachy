# Only a function found on the class binds the receiver. An instance can
# override the same class attribute with a plain function.
from typing import Callable, ClassVar


def minus() -> int:
    return -7


class Callback:
    def __call__(self) -> int:
        return 3


class C:
    go: ClassVar[Callable[[], int]] = minus
    size: ClassVar[Callable[[str], int]] = len
    callback: ClassVar[Callback] = Callback()
    bound: ClassVar[Callable[[], int]] = Callback().__call__

    def __init__(self) -> None:
        self.local: Callable[[], int] = minus

    @staticmethod
    def value() -> int:
        return -1


class Child(C):
    pass


saved = Child.go
alias = C
print(C.go(), saved(), alias.go(), C().size("abc"), C().callback(), C().bound())
print(C().local(), Child().value())
c = C()
c.go = lambda: 42
print(c.go(), C.go())
