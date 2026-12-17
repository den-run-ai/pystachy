from typing import Callable, ClassVar

def make(n: int) -> Callable[[int], int]:
    def inner(x: int) -> int:
        return n + x
    return inner

class C:
    go: ClassVar[Callable[[int], int]] = make(10)

a = C()
b = C()
b.go = make(20)

first = a.go
second = a.go

print(first == second)
print(first is second)
print(first is first)
