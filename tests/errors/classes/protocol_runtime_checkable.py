# error: isinstance() with Protocol Closer is not supported (CPython checks a @runtime_checkable protocol's methods by name only when the program runs) (compiling maybe(F) for the call at tests/errors/classes/protocol_runtime_checkable.py:26)
from typing import Protocol, runtime_checkable


@runtime_checkable
class Closer(Protocol):
    def close(self) -> str: ...


class F:
    def close(self) -> str:
        return "f closed"


class G:
    def open(self) -> str:
        return "g"


def maybe(x: object) -> str:
    if isinstance(x, Closer):
        return x.close()
    return "no"


print(maybe(F()), maybe(G()), maybe(3), isinstance(F(), Closer))
