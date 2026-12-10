# error: P.f(): its result has no fixed type (annotated object, Any or a TypeVar of the method alone), which a call through a stored interface needs: annotate it with a type or a union of types
from typing import Any, Protocol


class P(Protocol):
    def f(self) -> Any: ...


class C:
    def f(self) -> Any:
        return 3


# CPython: 3. Each call of an Any-annotated method takes the type its returns give, where a
# protocol's table entry gives one type for every implementation
p: P = C()
print(p.f())
