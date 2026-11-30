# Documented dynamic generator deviation (docs/dynamic-any.md): a generator whose send type is None
# (no Generator[Y, S, R] annotation) gives None for each yield's value. A value other than None
# sent to it through Any raises TypeError, as typed code rejects that send at compile time, where
# a generator function of its type uses a yield's value or yields from another; CPython delivers
# the value. Where none does, the value is unread and dropped, as in CPython (yield from:
# dynany_generator_send_lost_from.py).
# pystachy: dynamic-any
from typing import Any


def reads() -> Any:
    v = yield 1
    print("got", v)
    yield 2


r: Any = reads()
print(next(r))
try:
    r.send("x")
except TypeError as error:
    print("TypeError", error)
print(next(r))
