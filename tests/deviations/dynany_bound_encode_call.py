# pystachy: dynamic-any
# A str's encode method held in Any is a value as CPython's is, but its call through Any raises
# NotImplementedError, where CPython gives b'ab': its bytes result cannot become an Any value
# (o.encode() of an Any o is rejected at compile time for the same reason)
from typing import Any


def main() -> None:
    x: Any = "ab"
    m = getattr(x, "encode", None)
    print(m is not None)
    f: Any = m
    try:
        print(f())
    except NotImplementedError as e:
        print("NotImplementedError", e)


main()
