from typing import Callable
ops: dict[str, Callable[[int, int], int]] = {"add": lambda a, b: a + b, "mul": lambda a, b: a * b}
ops["sub"] = lambda a, b: a - b
print({k: f(6, 3) for k, f in ops.items()})
class T:
    table: dict[str, Callable[[int], int]] = {"neg": lambda x: -x}
T.table["sq"] = lambda x: x * x
print(T.table["neg"](4), T().table["sq"](5), sorted(T.table))
