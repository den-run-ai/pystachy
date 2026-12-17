from typing import Callable, ClassVar

def square(x: int) -> int:
    return x * x

class Base:
    go: ClassVar[Callable[[int], int]] = abs

class Child(Base):
    go: ClassVar[Callable[[int], int]] = square

def check(obj: Base) -> None:
    a = obj.go
    b = obj.go
    print(a == b)
    print(a is b)

check(Child())
