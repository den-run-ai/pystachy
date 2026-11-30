# Documented dynamic generator deviation (docs/dynamic-any.md): a generator whose send type is None
# that yields from another passes a sent value on to it in CPython. A value other than None sent to
# it through Any raises TypeError, as typed code rejects that send at compile time, where CPython
# delivers it to the generator it yields from (direct sends: dynany_generator_send_lost.py).
# pystachy: dynamic-any
from typing import Any


def inner() -> Any:
    v = yield "a"
    print("inner got", v)
    yield "b"


def outer() -> Any:
    yield from inner()


o: Any = outer()
print(next(o))
try:
    o.send("y")
except TypeError as error:
    print("TypeError", error)
print(next(o))
