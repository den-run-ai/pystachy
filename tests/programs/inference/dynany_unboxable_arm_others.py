# pystachy: dynamic-any
# An object held in Any whose class's operation gives a result that cannot become an Any value (a
# typed container) leaves that operation compiling on every other Any value: a subscript, a
# method call and a field read of lists, dicts and other classes' objects, which share its
# dispatcher, give CPython's results; the object's own operation is a documented deviation
# (tests/deviations/dynany_unboxable_result.py) (#1945)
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


class Other:
    def __init__(self) -> None:
        self.tags: Any = ["o"]

    def items(self) -> Any:
        return [("o", 2)]


t: Any = Table()
n: Any = Names()
p: Any = inspect.Parameter("x", inspect.Parameter.KEYWORD_ONLY)
q: Any = [5, 6]
x: Any = {"b": 2}
o: Any = Other()
print(q[1], x["b"], list(x.items()), o.items(), o.tags)
print(p.name, isinstance(t, Table), isinstance(n, Names))
typed = Names()
print(typed.items(), typed.tags, Table()[3])
