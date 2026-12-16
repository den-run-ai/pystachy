# A class read keeps the original closure. An instance read binds its
# receiver without dropping the factory's captured variable.
from typing import Callable, ClassVar


def make(n: int) -> Callable[[], int]:
    def inner(o: object = None) -> int:
        if o is None:
            return -1
        return n

    return inner


class C:
    go: ClassVar[Callable[[], int]] = make(7)


print(C.go(), C().go())
