# pystachy: dynamic-any
from typing import Any


class Idx:
    def __index__(self) -> int:
        return 3


def rep(a: Any, b: Any) -> Any:
    return a * b


try:
    print(rep(bytearray(b"z"), Idx()))
except TypeError as e:
    print("TypeError", e)
try:
    print(rep(Idx(), bytearray(b"z")))
except TypeError as e:
    print("TypeError", e)
ba: Any = bytearray(b"abcdef")
try:
    ba[1:3] = bytearray(b"XYZ")
except TypeError as e:
    print("TypeError", e)
try:
    ba[0] = 65
except TypeError as e:
    print("TypeError", e)
print(ba)
