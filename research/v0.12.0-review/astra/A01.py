from typing import Callable, ClassVar

def last(*args: int) -> int:
    return args[-1]

class Base:
    go: ClassVar[Callable[[int], int]] = abs

class Child(Base):
    go: ClassVar[Callable[[int], int]] = last

def run(obj: Base) -> None:
    try:
        print(obj.go(-7))
    except NotImplementedError:
        print("unsupported")

run(Child())
