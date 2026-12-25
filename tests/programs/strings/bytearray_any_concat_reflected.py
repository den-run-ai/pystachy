# pystachy: dynamic-any
# + and += of a bytearray and an object whose class defines __radd__, as CPython's: a bytearray
# concatenates by its sequence methods and has no number method for +, so the object's __radd__
# runs first and gives the result, for + and for += alike, with either operand typed or held in
# Any. A subclass of that class is asked the same way, by its own method where it has one, and
# an error its method raises is the operation's. A subclass of bytearray gives way for + but not
# for +=, whose TypeError names it; one that defines __radd__ is asked first on the right, and
# does not give way on the left. An object of a class without __radd__ raises CPython's
# TypeError on either side, and so does a reflecting object on the left (#2239).
from typing import Any


class R:
    def __radd__(self, other: object) -> int:
        print("R.__radd__", type(other).__name__)
        return 123


class Inherits(R):
    pass


class Overrides(R):
    def __radd__(self, other: object) -> int:
        print("Overrides.__radd__", type(other).__name__)
        return 456


class Wraps:
    # (its result is a bytearray, which a typed bytearray's += can keep)
    def __init__(self, tail: bytes) -> None:
        self.tail = tail

    def __radd__(self, other: bytearray) -> bytearray:
        print("Wraps.__radd__", type(other).__name__)
        r = bytearray(b"<")
        r.extend(other)
        r.extend(self.tail)
        return r


class Raises:
    def __radd__(self, other: object) -> int:
        raise ValueError("Raises.__radd__")


class Plain:
    pass


class Sub(bytearray):
    pass


class SubReflects(bytearray):
    def __radd__(self, other: object) -> str:
        return "SubReflects.__radd__ of a " + type(other).__name__


def sub(data: bytes) -> Sub:
    b = Sub()
    b.extend(data)
    return b


def reflects(data: bytes) -> SubReflects:
    b = SubReflects()
    b.extend(data)
    return b


def shown(v: Any) -> str:
    # (a subclass's object by its bytes: its repr() names bytearray here)
    if isinstance(v, bytearray):
        return type(v).__name__ + " " + repr(bytes(v))
    return type(v).__name__ + " " + repr(v)


def both(label: str, x: Any, y: Any) -> None:
    # x + y, then x += y, of two Any values
    try:
        print(label, "+", shown(x + y))
    except (TypeError, ValueError) as e:
        print(label, "+", type(e).__name__, e)
    try:
        x += y
        print(label, "+=", shown(x))
    except (TypeError, ValueError) as e:
        print(label, "+=", type(e).__name__, e)


def typed_left() -> None:
    # a typed bytearray and an Any value
    ba = bytearray(b"a")
    r: Any = R()
    print(ba + r)
    w: Any = Wraps(b">")
    print(ba + w)
    alias = ba
    ba += w
    print(ba, ba is alias, alias)
    held: Any = bytearray(b"!")
    alias = ba
    ba += held
    print(ba, ba is alias)
    p: Any = Plain()
    try:
        print(ba + p)
    except TypeError as e:
        print("TypeError", e)
    try:
        ba += p
    except TypeError as e:
        print("TypeError", e)
    # a bytearray variable that holds a subclass's object: + gives way, += does not
    s: bytearray = sub(b"s")
    print(s + w)
    try:
        s += w
    except TypeError as e:
        print("TypeError", e)
    s += held
    print(type(s).__name__, bytes(s))


def typed_right() -> None:
    # a bytearray held in Any and a typed object
    x: Any = bytearray(b"b")
    r = R()
    print(x + r)
    x += r
    print(x)
    x = bytearray(b"c")
    w = Wraps(b"]")
    print(x + w)
    x += w
    print(x)
    x += Overrides()
    print(x)
    x = bytearray(b"d")
    p = Plain()
    try:
        print(x + p)
    except TypeError as e:
        print("TypeError", e)
    try:
        x += p
    except TypeError as e:
        print("TypeError", e)
    print(x)
    y: Any = r
    try:
        print(y + bytearray(b"e"))
    except TypeError as e:
        print("TypeError", e)
    try:
        y += bytearray(b"e")
    except TypeError as e:
        print("TypeError", e)


both("bytearray R", bytearray(b"a"), R())
both("bytearray Inherits", bytearray(b"a"), Inherits())
both("bytearray Overrides", bytearray(b"a"), Overrides())
both("bytearray Wraps", bytearray(b"a"), Wraps(b">"))
both("bytearray Raises", bytearray(b"a"), Raises())
both("bytearray Plain", bytearray(b"a"), Plain())
both("bytearray Sub", bytearray(b"a"), sub(b"b"))
both("bytearray SubReflects", bytearray(b"a"), reflects(b"b"))
both("Sub R", sub(b"a"), R())
both("Sub Wraps", sub(b"a"), Wraps(b">"))
both("Sub Plain", sub(b"a"), Plain())
both("Sub bytearray", sub(b"a"), bytearray(b"b"))
both("Sub SubReflects", sub(b"a"), reflects(b"b"))
both("SubReflects R", reflects(b"a"), R())
both("SubReflects SubReflects", reflects(b"a"), reflects(b"b"))
both("R bytearray", R(), bytearray(b"a"))
both("Plain bytearray", Plain(), bytearray(b"a"))
both("R Sub", R(), sub(b"a"))
typed_left()
typed_right()
