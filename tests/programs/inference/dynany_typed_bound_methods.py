# pystachy: dynamic-any
# A method bound to a typed str, list[Any] or dict[Any, Any] can become an Any value: the
# builtin method of that object, which calls as the method does and compares equal to the same
# method read from the object through Any.
from typing import Any


def take(cb: Any, x: Any) -> Any:
    return cb(x)


zs: list[Any] = []
take(zs.append, 7)
words = "a-b"
print(zs, take(words.split, "-"))
table: dict[Any, Any] = {"k": 1}
held: Any = table
got: Any = table.get
print(got("k"), got("x", 0), got == held.get, got.__qualname__)
