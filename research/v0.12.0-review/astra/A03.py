from typing import Callable, ClassVar

def initial() -> int:
    return 10

def replacement(unused: int = 0) -> int:
    return 42

class C:
    go: ClassVar[Callable[[], int]] = initial

obj = C()
C.go = replacement

print(C.go())

try:
    print(obj.go())
except NotImplementedError:
    print("unsupported")
