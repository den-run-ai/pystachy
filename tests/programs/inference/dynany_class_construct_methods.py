# pystachy: dynamic-any
# A class with methods, called only through Any, gets the boxed instance layout that its
# construction needs, as a class without methods does; a typed construction elsewhere does not
# give it one either.
from typing import Any


class Record:
    def __init__(self, value: int) -> None:
        self.value = value

    def read(self) -> int:
        return self.value * 10

    def __str__(self) -> str:
        return f"Record({self.value})"


class Typed:
    def __init__(self, value: int) -> None:
        self.value = value

    def twice(self) -> int:
        return self.value * 2


factory: Any = Record
r = factory(7)
print(r.value, r.read(), r, type(r).__name__, isinstance(r, Record))
t = Typed(1)
print(t.twice())
other: Any = Typed
u = other(4)
print(u.twice(), type(u) is Typed)
try:
    factory()
except TypeError as exc:
    print("TypeError", "value" in str(exc))
