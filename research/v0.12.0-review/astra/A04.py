from dataclasses import dataclass
from typing import Callable, ClassVar

def increment(x: int) -> int:
    return x + 1

def choose() -> Callable[[int], int]:
    return increment

@dataclass
class C:
    go: ClassVar[Callable[[int], int]] = choose()

try:
    print(C().go(4))
except TypeError:
    print("bound")
