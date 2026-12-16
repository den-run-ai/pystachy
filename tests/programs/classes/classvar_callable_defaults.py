# Both the raw and receiver-bound calls fit a default or *args.
from typing import Callable, ClassVar


def value(c: "C | None" = None) -> int:
    return 5 if c is None else c.n


def count(*args) -> int:
    return len(args)


class C:
    n: int = 7
    go: ClassVar[Callable[[], int]] = value
    read: ClassVar[Callable[[], int]] = lambda c=None: 4 if c is None else c.n
    size: ClassVar[Callable[[], int]] = count
    # This lambda needs an integer. Only the class and the instance's
    # replacement are ever called, so its body need not accept a C.
    add: ClassVar[Callable[[], int]] = lambda i=3: i + 1


c = C()
saved = c.go
print(C.go(), c.go(), C.read(), c.read(), C.size(), c.size())
c.go = value
c.read = C.read
c.size = count
c.add = value
c.n = 11
print(saved(), c.go(), c.read(), c.size(), C.add(), c.add())
C.go = lambda x=None: 9 if x is None else x.n + 1
print(C.go(), C().go(), c.go(), saved())
