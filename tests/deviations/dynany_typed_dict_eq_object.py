# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype): == and != of
# a typed dict, such as a dict[str, int], and an object held as an Any value whose class has a
# comparison method of the program's own (its own class's or a subclass's of one of lib's, such as
# OrderedDict's) raise NotImplementedError, where CPython passes the dict itself to the method,
# which no Any value can hold. An object of one of lib's mappings (OrderedDict, Counter,
# defaultdict, a mapping proxy) compares with a new dict of the typed dict's items, so a value's
# __eq__ that changes the typed dict during that comparison is not seen. With a dict held as an
# Any value both are read in place, as CPython's are (tests/programs/inference/
# dynany_typed_dict_eq_live.py, #1996). CPython prints "Eq.__eq__ dict" before each of True, True
# and False, "Sub.__eq__ dict" before True, and True {'a': 1, 'b': 3}.
from collections import OrderedDict
from typing import Any

n: dict[str, int] = {"a": 1, "b": 2}


class Eq:
    def __eq__(self, other: object) -> bool:
        print("Eq.__eq__", type(other).__name__)
        return True


class Sub(OrderedDict[str, int]):
    def __eq__(self, other: object) -> bool:
        print("Sub.__eq__", type(other).__name__)
        return True


class Mut:
    def __init__(self, want: int) -> None:
        self.want = want

    def __eq__(self, other: object) -> bool:
        if self.want == 0:
            n["b"] = 3
            return True
        return other == self.want


e: Any = Eq()
s: Any = Sub([("a", 1)])
try:
    print(n == e)
except NotImplementedError as x:
    print("NotImplementedError", x)
try:
    print(e == n)
except NotImplementedError as x:
    print("NotImplementedError", x)
try:
    print(n != e)
except NotImplementedError as x:
    print("NotImplementedError", x)
try:
    print(n == s)
except NotImplementedError as x:
    print("NotImplementedError", x)
o: Any = OrderedDict([("a", Mut(0)), ("b", Mut(3))])
print(n == o, n)
