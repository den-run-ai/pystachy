# pystachy: dynamic-any
# Documented deviation (docs/dynamic-any.md#formatting-attributes-and-unsupported-values): + and
# += of an object held in Any and a typed bytes raise NotImplementedError where they run, as the
# object's method would be given the bytes, which cannot become an Any value; CPython calls the
# method, or raises TypeError where its class has none. A bytearray, a list and every other
# builtin value give CPython's result (strings/bytes_any_concat.py).
from typing import Any


class Plain:
    pass


class Adds:
    def __add__(self, other: object) -> str:
        return "Adds.__add__"


def run(o: Any) -> None:
    try:
        print(o + b"x")
    except NotImplementedError as e:
        print("NotImplementedError", e)
    try:
        o += b"x"
        print(o)
    except NotImplementedError as e:
        print("NotImplementedError", e)


run(Plain())
run(Adds())
