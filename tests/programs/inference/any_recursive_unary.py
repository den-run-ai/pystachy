# -> Any in a module that does not opt in to dynamic Any, on a function that negates its own result
# before its return gives a type: the arm that does not recurse, 1, gives it.
from typing import Any

def negate(n: int) -> Any:
    return 1 if n <= 1 else -negate(n - 1)

print(negate(5))
