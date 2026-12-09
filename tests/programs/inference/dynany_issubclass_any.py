# pystachy: dynamic-any
# issubclass() of a class held in Any, as either argument: the class object it holds, from type(x)
# or a class named; a value that is no class raises CPython's TypeError once both are evaluated
from typing import Any

class A:
    pass

class B(A):
    pass

class C:
    pass

def check(k: Any, base: Any) -> None:
    try:
        print(issubclass(k, base))
    except TypeError as e:
        print("TypeError", e)

def main() -> None:
    o: Any = B()
    print(issubclass(type(o), A), issubclass(type(o), C), issubclass(type(o), (C, A)), issubclass(type(o), object))
    k: Any = B
    print(issubclass(k, A), issubclass(k, B), issubclass(A, k) if False else issubclass(k, (int, str)))
    n: Any = 3
    print(issubclass(type(n), int), issubclass(type(n), A), issubclass(type(n), object))
    check(k, A)
    check(n, A)
    check(B, k)
    check(A, k)
    check(k, n)
    for t in [int, str, B]:
        print(issubclass(t, A))

main()
