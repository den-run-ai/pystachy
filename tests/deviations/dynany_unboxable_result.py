# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype): an operation
# through an Any value whose class's own case gives a result that cannot become an Any value (a
# typed container, an IntEnum member) raises NotImplementedError where that case runs, where
# CPython gives the result. Every other Any value's operation of that kind compiles and runs
# (tests/programs/inference/dynany_unboxable_arm_others.py); typed code reads the result (#1945).
# CPython prints {'k': 3}, [('n', 1)], ['a'] and KEYWORD_ONLY, then the typed reads' line.
import inspect
from typing import Any


class Table:
    def __getitem__(self, k: int) -> dict[str, int]:
        return {"k": k}


class Names:
    def __init__(self) -> None:
        self.tags: list[str] = ["a"]

    def items(self) -> list[tuple[str, int]]:
        return [("n", 1)]


t: Any = Table()
n: Any = Names()
p: Any = inspect.Parameter("x", inspect.Parameter.KEYWORD_ONLY)
try:
    print(t[3])
except NotImplementedError as e:
    print("NotImplementedError", e)
try:
    print(n.items())
except NotImplementedError as e:
    print("NotImplementedError", e)
try:
    print(n.tags)
except NotImplementedError as e:
    print("NotImplementedError", e)
try:
    print(p.kind.name)
except NotImplementedError as e:
    print("NotImplementedError", e)
typed = Names()
print(Table()[3], typed.items(), typed.tags, inspect.Parameter("x", inspect.Parameter.KEYWORD_ONLY).kind.name)
