from typing import Callable, ClassVar

def choose() -> Callable[[str], str]:
    return str.lower

class C:
    low: ClassVar[Callable[[str], str]] = choose()

def argument() -> str:
    print("argument")
    return "ABC"

try:
    print(C().low(argument()))
except TypeError:
    print(C.low(argument()))
except NotImplementedError:
    print("unsupported")
