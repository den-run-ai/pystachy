# pystachy: dynamic-any
# A Callable made from a class keeps type() of that class's kind: type, as CPython says.
from typing import Any, Callable

typed: Callable[[str], int] = int
value: Any = typed
print(value("7"))
cls = type(value)
print(cls.__name__, cls is type, cls is type(str))
