# issubclass() of an enum class with members held where None may replace it (a field that a
# constructor's untyped parameter set): CPython tests the second argument's items in order, a
# first argument that is None raising at the first item and an item that is None where it is
# reached, unless an earlier item matched; an empty tuple tests nothing.
from enum import Enum


class Color(Enum):
    RED = 1


class Plain:
    pass


class Holder:
    def __init__(self, k):
        self.k = k


h = Holder(Color)
print("held", issubclass(h.k, Enum), issubclass(h.k, (int, Color)), issubclass(Plain, h.k), issubclass(int, (h.k, int)))
h.k = None
try:
    print('issubclass(h.k, object)', issubclass(h.k, object))
except TypeError as e:
    print('issubclass(h.k, object)', "TypeError", e)
try:
    print('issubclass(h.k, Enum)', issubclass(h.k, Enum))
except TypeError as e:
    print('issubclass(h.k, Enum)', "TypeError", e)
try:
    print('issubclass(h.k, (int, Color))', issubclass(h.k, (int, Color)))
except TypeError as e:
    print('issubclass(h.k, (int, Color))', "TypeError", e)
try:
    print('issubclass(h.k, Exception)', issubclass(h.k, Exception))
except TypeError as e:
    print('issubclass(h.k, Exception)', "TypeError", e)
try:
    print('issubclass(h.k, ())', issubclass(h.k, ()))
except TypeError as e:
    print('issubclass(h.k, ())', "TypeError", e)
try:
    print('issubclass(int, (str, h.k))', issubclass(int, (str, h.k)))
except TypeError as e:
    print('issubclass(int, (str, h.k))', "TypeError", e)
try:
    print('issubclass(int, (h.k, int))', issubclass(int, (h.k, int)))
except TypeError as e:
    print('issubclass(int, (h.k, int))', "TypeError", e)
try:
    print('issubclass(int, (int, h.k))', issubclass(int, (int, h.k)))
except TypeError as e:
    print('issubclass(int, (int, h.k))', "TypeError", e)
try:
    print('issubclass(Plain, h.k)', issubclass(Plain, h.k))
except TypeError as e:
    print('issubclass(Plain, h.k)', "TypeError", e)
try:
    print('issubclass(Plain, (Plain, h.k))', issubclass(Plain, (Plain, h.k)))
except TypeError as e:
    print('issubclass(Plain, (Plain, h.k))', "TypeError", e)
try:
    print('issubclass(Plain, (int, h.k))', issubclass(Plain, (int, h.k)))
except TypeError as e:
    print('issubclass(Plain, (int, h.k))', "TypeError", e)
try:
    print('issubclass(Color, (h.k, Enum))', issubclass(Color, (h.k, Enum)))
except TypeError as e:
    print('issubclass(Color, (h.k, Enum))', "TypeError", e)
try:
    print('issubclass(Color, (Enum, h.k))', issubclass(Color, (Enum, h.k)))
except TypeError as e:
    print('issubclass(Color, (Enum, h.k))', "TypeError", e)
