# pystachy: dynamic-any
# In a module that compiles Any dynamically, a protocol's parameter annotated Any is Any storage,
# and an implementation's parameter of another type takes it as that type: unlike a parameter
# annotated object (protocol_object_param_narrow.py), the narrower implementation compiles
from typing import Any, Protocol


class P(Protocol):
    def take(self, other: Any) -> str: ...


class C:
    def take(self, other: int) -> str:
        return "int " + str(other + 1)


p: P = C()
print(p.take(1), p.take(41))
