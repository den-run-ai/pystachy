from typing import Callable, ClassVar

def make(n: int) -> Callable[[int], int]:
    def inner(*args: int) -> int:
        return n
    return inner

class C:
    go: ClassVar[Callable[[int], int]] = make(1)

obj = C()
C.go = make(2)

a = obj.go
b = obj.go

print(a == b)
print(hash(a) == hash(b))

d = {a: 10}
d[b] = 20

print(len(d))
print(d[a])
