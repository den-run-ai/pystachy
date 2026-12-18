# pystachy: dynamic-any
# Concatenation of a bytearray held in Any, as CPython's: + and += with another bytearray held in
# Any, with a typed bytearray on either side, with a typed bytes on the right (which no Any value
# holds), the same object after +=, and CPython's TypeError for other operands in either order
# (#2235).
from typing import Any


def run(b: Any, c: Any) -> None:
    b += c
    print(b)


def plus(b: Any, c: Any) -> None:
    print(b + c)


def show(label: str, b: Any, c: Any) -> None:
    try:
        print(label, b + c)
    except TypeError as e:
        print(label, "TypeError", e)
    try:
        b += c
        print(label, b)
    except TypeError as e:
        print(label, "TypeError", e)


run(bytearray(b"ab"), bytearray(b"cd"))
plus(bytearray(b"ab"), bytearray(b"cd"))

ba = bytearray(b"xy")
held: Any = bytearray(b"z")
ba += held
print(ba, ba + held, held + ba)

x: Any = bytearray(b"ab")
alias = x
x += bytearray(b"cd")
print(x is alias, alias)
y = x + b"!"
print(y is x, y, x)
x += b"ef"
print(x is alias, alias)

others: list[Any] = [1, "s", [1], None, 1.5, (1,), {1: 2}]
for o in others:
    show(type(o).__name__, bytearray(b"ab"), o)
    show("r" + type(o).__name__, o, bytearray(b"ab"))
