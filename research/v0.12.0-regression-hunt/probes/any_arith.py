# pystachy: dynamic-any
from typing import Any

def f(a: Any, b: Any) -> Any:
    return a + b, a - b, a * b, a // b, a % b, a ** 2, -a, abs(a), a / b
print(f(7, 2)); print(f(7.5, 2)); print(f(-7, 3)); print(f(10**20, 3))
print(f(True, 2))
