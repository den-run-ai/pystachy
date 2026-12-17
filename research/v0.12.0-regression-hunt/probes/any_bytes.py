# pystachy: dynamic-any
from typing import Any

b: Any = b"abc"
print(b[0], b[1:], b + b"d", b.decode(), list(b), b.hex(), bytes(b), bytearray(b))
ba: Any = bytearray(b"xy")
ba.append(122); ba[0] = 65
print(ba, len(ba), ba.decode())
