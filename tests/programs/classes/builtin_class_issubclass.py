# issubclass() of a builtin class named directly, against builtin, ordinary, exception and enum
# classes and tuples of them, as CPython's builtin classes derive from themselves and object only,
# and bool from int; arguments are evaluated in order.
from enum import Enum


class Color(Enum):
    RED = 1


class Plain:
    pass


class MyErr(Exception):
    pass


def first():
    print("first")
    return bool


def second():
    print("second")
    return Color


print("builtin", issubclass(bool, int), issubclass(int, bool), issubclass(int, str), issubclass(int, int),
      issubclass(int, object), issubclass(type, object), issubclass(object, int), issubclass(float, int))
print("tuple", issubclass(int, (str, float)), issubclass(bool, (str, int)), issubclass(str, ()),
      issubclass(dict, (list, object)))
print("ordinary", issubclass(int, Plain), issubclass(bool, (Plain, int)), issubclass(str, (Plain, bytes)))
print("exception", issubclass(bool, Exception), issubclass(int, (Exception, MyErr)), issubclass(bool, MyErr),
      issubclass(bool, (int, Exception)), issubclass(str, (Plain, ValueError)))
print("enum", issubclass(int, Color), issubclass(int, (Color, int)), issubclass(str, (Plain, Color)))
print("order", issubclass(first(), (second(), int)), issubclass(first(), (MyErr, second())))


def local() -> None:
    k = bool
    print("local", issubclass(k, int), issubclass(k, (str, Plain)), issubclass(k, Exception))


local()
