# error: P.ident(): its parameter 'x' has no fixed type (annotated object, Any or a TypeVar of the method alone), which a call through a stored interface needs: annotate it with a type or a union of types
from typing import Protocol, TypeVar

T = TypeVar("T")


class P(Protocol):
    def ident(self, x: T) -> T: ...


class C:
    def ident(self, x: T) -> T:
        return x


# CPython: 3. The method's own TypeVar is bound by each call, where a protocol's table entry
# takes one type for every implementation (Protocol[T] binds it for the protocol instead)
p: P = C()
print(p.ident(3))
