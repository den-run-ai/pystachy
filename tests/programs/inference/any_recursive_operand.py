# -> Any in a module that does not opt in to dynamic Any, on a function that calls itself in an
# operand before its return gives a type: the arm that does not recurse, 1, gives it.
from typing import Any

def fact(n: int) -> Any:
    return 1 if n <= 1 else n * fact(n - 1)

print(fact(5))
