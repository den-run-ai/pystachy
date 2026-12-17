from typing import Callable, ClassVar

def count(*args: int) -> int:
    return len(args)

class Base:
    go: ClassVar[Callable[[int], int]] = abs

class Child(Base):
    go: ClassVar[Callable[[int], int]] = count

def invoke(obj: Base) -> int:
    return obj.go(7)

def construct(NotImplementedError: int) -> Child:
    return Child()

try:
    print(invoke(construct(0)))
except NotImplementedError:
    print("unsupported")
