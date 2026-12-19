# pystachy: dynamic-any
# weakref.ref called through Any: its class, the generic ReferenceType, has no fixed annotated
# initializer that a factory could prepare, so the call raises NotImplementedError where CPython
# makes the reference. Arguments still run first, and the same call written directly works.
import weakref
from typing import Any


class Target:
    pass


def argument(o: Target) -> Target:
    print("argument")
    return o


o = Target()
direct = weakref.ref(o)
print("direct", direct() is o)
makeref: Any = weakref.ref
try:
    r = makeref(argument(o), None)
    print("constructed", r() is o)
except NotImplementedError as exc:
    print("NotImplementedError:", str(exc))
