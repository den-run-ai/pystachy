# issubclass() of an exception class's class object, named or computed, against builtin, ordinary
# and enum classes and tuples mixing them with exception classes: an exception class derives from
# object and its exception bases only, NoneType's class object from object; arguments are evaluated
# in order, and None as the first argument raises TypeError once both are, as does an enum class
# value that is None where the items reach it.
from enum import Enum


class Color(Enum):
    RED = 1


class Plain:
    pass


class MyErr(Exception):
    pass


class Sub(MyErr):
    pass


def item(x):
    print("item")
    return x


print("named", issubclass(ValueError, object), issubclass(MyErr, int), issubclass(KeyError, Plain),
      issubclass(KeyError, Color), issubclass(Sub, (str, MyErr)), issubclass(Exception, (int, Exception)),
      issubclass(LookupError, (Plain, KeyError)), issubclass(MyErr, (Color, BaseException)))


def kind(t: type[BaseException]) -> None:
    print("computed", issubclass(t, object), issubclass(t, (int, MyErr)), issubclass(t, (Plain, Color, ValueError)),
          issubclass(t, (str, BaseException)), issubclass(t, int))


kind(Sub)
kind(KeyError)
kind(ValueError)


def caught(n: int) -> None:
    e = None
    try:
        if n == 0:
            raise Sub()
        if n == 1:
            raise KeyError()
    except Exception as x:
        e = x
    print("type", issubclass(type(e), object), issubclass(type(e), (int, Exception)),
          issubclass(type(e), (Plain, KeyError)), issubclass(type(e), (str, BaseException)))


caught(0)
caught(1)
caught(2)
print("order", issubclass(item(MyErr), (item(Color), Exception)))


def missing(t: type[BaseException] | None) -> None:
    try:
        print(issubclass(t, (int, object)))
    except TypeError as e:
        print("TypeError", e)


missing(MyErr)
missing(None)


class Holder:
    def __init__(self, k):
        self.k = k


h = Holder(Color)
print("held", issubclass(ValueError, (h.k, Exception)), issubclass(KeyError, (Plain, h.k)))
h.k = None
try:
    print('issubclass(ValueError, (h.k, Exception))', issubclass(ValueError, (h.k, Exception)))
except TypeError as e:
    print('issubclass(ValueError, (h.k, Exception))', "TypeError", e)
try:
    print('issubclass(ValueError, (Exception, h.k))', issubclass(ValueError, (Exception, h.k)))
except TypeError as e:
    print('issubclass(ValueError, (Exception, h.k))', "TypeError", e)
try:
    print('issubclass(ValueError, (object, h.k))', issubclass(ValueError, (object, h.k)))
except TypeError as e:
    print('issubclass(ValueError, (object, h.k))', "TypeError", e)
try:
    print('issubclass(ValueError, (int, h.k))', issubclass(ValueError, (int, h.k)))
except TypeError as e:
    print('issubclass(ValueError, (int, h.k))', "TypeError", e)
try:
    print('issubclass(ValueError, (KeyError, h.k, LookupError))', issubclass(ValueError, (KeyError, h.k, LookupError)))
except TypeError as e:
    print('issubclass(ValueError, (KeyError, h.k, LookupError))', "TypeError", e)
try:
    print('issubclass(KeyError, (LookupError, int, h.k))', issubclass(KeyError, (LookupError, int, h.k)))
except TypeError as e:
    print('issubclass(KeyError, (LookupError, int, h.k))', "TypeError", e)
try:
    print('issubclass(KeyError, (int, h.k, LookupError))', issubclass(KeyError, (int, h.k, LookupError)))
except TypeError as e:
    print('issubclass(KeyError, (int, h.k, LookupError))', "TypeError", e)
