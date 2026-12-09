# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype): | of a
# typed dict, such as a dict[str, int], and an object of a class held as an Any value raises
# NotImplementedError, where CPython passes the dict itself to the object's __or__ or __ror__,
# which no Any value can hold. So does a mapping proxy held as an Any value with the dict on its
# right, whose merge reads the dict's items one by one, where a key's __eq__ may change them. With
# a dict, a mapping proxy (the dict on its left) or a value that is no mapping held as an Any value
# it is CPython's (tests/programs/inference/dynany_mappingproxy_or.py, #1945). CPython prints
# "Pair.__ror__ {'a': 1}", "Pair.__or__ {'a': 1}", OrderedDict({'a': 1, 'b': 2}) and {'z': 9, 'a': 1}.
from collections import OrderedDict
from types import MappingProxyType
from typing import Any


class Pair:
    def __or__(self, other: Any) -> str:
        return "Pair.__or__ " + str(other)

    def __ror__(self, other: Any) -> str:
        return "Pair.__ror__ " + str(other)


d: dict[str, int] = {"a": 1}
x: Any = Pair()
o: Any = OrderedDict({"b": 2})
try:
    print(d | x)
except NotImplementedError as e:
    print("NotImplementedError", e)
try:
    print(x | d)
except NotImplementedError as e:
    print("NotImplementedError", e)
try:
    print(d | o)
except NotImplementedError as e:
    print("NotImplementedError", e)
p: Any = MappingProxyType({"z": 9})
try:
    print(p | d)
except NotImplementedError as e:
    print("NotImplementedError", e)
