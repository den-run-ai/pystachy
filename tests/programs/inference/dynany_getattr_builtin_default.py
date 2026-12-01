# pystachy: dynamic-any
# getattr(v, name, default) of a builtin value held in Any, for every attribute name CPython 3.13
# gives None, bool, int, float, str, list, dict and tuple: the default never stands in for a name
# the value's type has (hasattr() answers True); where Pystachy cannot give the attribute it
# raises NotImplementedError rather than the AttributeError the default takes (#1807). A name the
# type lacks still gives the default. (The names are split among small functions.)
from typing import Any


class Missing:
    pass


def ints() -> list[int]:
    return [1, 2]


M: Any = Missing()
kinds = ["None", "bool", "int", "float", "str", "list", "dict", "tuple", "list[int]"]
vals: list[Any] = [None, True, 7, 1.5, "s", [1], {1: 2}, (1,), ints()]
hidden: list[list[str]] = [[] for _ in kinds]


def probe0(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__abs__", M), Missing) and hasattr(v, "__abs__"):
            hidden[k].append("__abs__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__add__", M), Missing) and hasattr(v, "__add__"):
            hidden[k].append("__add__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__and__", M), Missing) and hasattr(v, "__and__"):
            hidden[k].append("__and__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__bool__", M), Missing) and hasattr(v, "__bool__"):
            hidden[k].append("__bool__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__ceil__", M), Missing) and hasattr(v, "__ceil__"):
            hidden[k].append("__ceil__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__class__", M), Missing) and hasattr(v, "__class__"):
            hidden[k].append("__class__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__class_getitem__", M), Missing) and hasattr(v, "__class_getitem__"):
            hidden[k].append("__class_getitem__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__contains__", M), Missing) and hasattr(v, "__contains__"):
            hidden[k].append("__contains__")
    except NotImplementedError:
        pass


def probe1(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__delattr__", M), Missing) and hasattr(v, "__delattr__"):
            hidden[k].append("__delattr__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__delitem__", M), Missing) and hasattr(v, "__delitem__"):
            hidden[k].append("__delitem__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__dir__", M), Missing) and hasattr(v, "__dir__"):
            hidden[k].append("__dir__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__divmod__", M), Missing) and hasattr(v, "__divmod__"):
            hidden[k].append("__divmod__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__doc__", M), Missing) and hasattr(v, "__doc__"):
            hidden[k].append("__doc__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__eq__", M), Missing) and hasattr(v, "__eq__"):
            hidden[k].append("__eq__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__float__", M), Missing) and hasattr(v, "__float__"):
            hidden[k].append("__float__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__floor__", M), Missing) and hasattr(v, "__floor__"):
            hidden[k].append("__floor__")
    except NotImplementedError:
        pass


def probe2(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__floordiv__", M), Missing) and hasattr(v, "__floordiv__"):
            hidden[k].append("__floordiv__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__format__", M), Missing) and hasattr(v, "__format__"):
            hidden[k].append("__format__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__ge__", M), Missing) and hasattr(v, "__ge__"):
            hidden[k].append("__ge__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__getattribute__", M), Missing) and hasattr(v, "__getattribute__"):
            hidden[k].append("__getattribute__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__getformat__", M), Missing) and hasattr(v, "__getformat__"):
            hidden[k].append("__getformat__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__getitem__", M), Missing) and hasattr(v, "__getitem__"):
            hidden[k].append("__getitem__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__getnewargs__", M), Missing) and hasattr(v, "__getnewargs__"):
            hidden[k].append("__getnewargs__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__getstate__", M), Missing) and hasattr(v, "__getstate__"):
            hidden[k].append("__getstate__")
    except NotImplementedError:
        pass


def probe3(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__gt__", M), Missing) and hasattr(v, "__gt__"):
            hidden[k].append("__gt__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__hash__", M), Missing) and hasattr(v, "__hash__"):
            hidden[k].append("__hash__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__iadd__", M), Missing) and hasattr(v, "__iadd__"):
            hidden[k].append("__iadd__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__imul__", M), Missing) and hasattr(v, "__imul__"):
            hidden[k].append("__imul__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__index__", M), Missing) and hasattr(v, "__index__"):
            hidden[k].append("__index__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__init__", M), Missing) and hasattr(v, "__init__"):
            hidden[k].append("__init__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__init_subclass__", M), Missing) and hasattr(v, "__init_subclass__"):
            hidden[k].append("__init_subclass__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__int__", M), Missing) and hasattr(v, "__int__"):
            hidden[k].append("__int__")
    except NotImplementedError:
        pass


def probe4(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__invert__", M), Missing) and hasattr(v, "__invert__"):
            hidden[k].append("__invert__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__ior__", M), Missing) and hasattr(v, "__ior__"):
            hidden[k].append("__ior__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__iter__", M), Missing) and hasattr(v, "__iter__"):
            hidden[k].append("__iter__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__le__", M), Missing) and hasattr(v, "__le__"):
            hidden[k].append("__le__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__len__", M), Missing) and hasattr(v, "__len__"):
            hidden[k].append("__len__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__lshift__", M), Missing) and hasattr(v, "__lshift__"):
            hidden[k].append("__lshift__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__lt__", M), Missing) and hasattr(v, "__lt__"):
            hidden[k].append("__lt__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__mod__", M), Missing) and hasattr(v, "__mod__"):
            hidden[k].append("__mod__")
    except NotImplementedError:
        pass


def probe5(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__mul__", M), Missing) and hasattr(v, "__mul__"):
            hidden[k].append("__mul__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__ne__", M), Missing) and hasattr(v, "__ne__"):
            hidden[k].append("__ne__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__neg__", M), Missing) and hasattr(v, "__neg__"):
            hidden[k].append("__neg__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__new__", M), Missing) and hasattr(v, "__new__"):
            hidden[k].append("__new__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__or__", M), Missing) and hasattr(v, "__or__"):
            hidden[k].append("__or__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__pos__", M), Missing) and hasattr(v, "__pos__"):
            hidden[k].append("__pos__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__pow__", M), Missing) and hasattr(v, "__pow__"):
            hidden[k].append("__pow__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__radd__", M), Missing) and hasattr(v, "__radd__"):
            hidden[k].append("__radd__")
    except NotImplementedError:
        pass


def probe6(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__rand__", M), Missing) and hasattr(v, "__rand__"):
            hidden[k].append("__rand__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rdivmod__", M), Missing) and hasattr(v, "__rdivmod__"):
            hidden[k].append("__rdivmod__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__reduce__", M), Missing) and hasattr(v, "__reduce__"):
            hidden[k].append("__reduce__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__reduce_ex__", M), Missing) and hasattr(v, "__reduce_ex__"):
            hidden[k].append("__reduce_ex__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__repr__", M), Missing) and hasattr(v, "__repr__"):
            hidden[k].append("__repr__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__reversed__", M), Missing) and hasattr(v, "__reversed__"):
            hidden[k].append("__reversed__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rfloordiv__", M), Missing) and hasattr(v, "__rfloordiv__"):
            hidden[k].append("__rfloordiv__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rlshift__", M), Missing) and hasattr(v, "__rlshift__"):
            hidden[k].append("__rlshift__")
    except NotImplementedError:
        pass


def probe7(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__rmod__", M), Missing) and hasattr(v, "__rmod__"):
            hidden[k].append("__rmod__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rmul__", M), Missing) and hasattr(v, "__rmul__"):
            hidden[k].append("__rmul__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__ror__", M), Missing) and hasattr(v, "__ror__"):
            hidden[k].append("__ror__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__round__", M), Missing) and hasattr(v, "__round__"):
            hidden[k].append("__round__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rpow__", M), Missing) and hasattr(v, "__rpow__"):
            hidden[k].append("__rpow__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rrshift__", M), Missing) and hasattr(v, "__rrshift__"):
            hidden[k].append("__rrshift__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rshift__", M), Missing) and hasattr(v, "__rshift__"):
            hidden[k].append("__rshift__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rsub__", M), Missing) and hasattr(v, "__rsub__"):
            hidden[k].append("__rsub__")
    except NotImplementedError:
        pass


def probe8(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__rtruediv__", M), Missing) and hasattr(v, "__rtruediv__"):
            hidden[k].append("__rtruediv__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__rxor__", M), Missing) and hasattr(v, "__rxor__"):
            hidden[k].append("__rxor__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__setattr__", M), Missing) and hasattr(v, "__setattr__"):
            hidden[k].append("__setattr__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__setitem__", M), Missing) and hasattr(v, "__setitem__"):
            hidden[k].append("__setitem__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__sizeof__", M), Missing) and hasattr(v, "__sizeof__"):
            hidden[k].append("__sizeof__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__str__", M), Missing) and hasattr(v, "__str__"):
            hidden[k].append("__str__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__sub__", M), Missing) and hasattr(v, "__sub__"):
            hidden[k].append("__sub__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__subclasshook__", M), Missing) and hasattr(v, "__subclasshook__"):
            hidden[k].append("__subclasshook__")
    except NotImplementedError:
        pass


def probe9(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "__truediv__", M), Missing) and hasattr(v, "__truediv__"):
            hidden[k].append("__truediv__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__trunc__", M), Missing) and hasattr(v, "__trunc__"):
            hidden[k].append("__trunc__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "__xor__", M), Missing) and hasattr(v, "__xor__"):
            hidden[k].append("__xor__")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "append", M), Missing) and hasattr(v, "append"):
            hidden[k].append("append")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "as_integer_ratio", M), Missing) and hasattr(v, "as_integer_ratio"):
            hidden[k].append("as_integer_ratio")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "bit_count", M), Missing) and hasattr(v, "bit_count"):
            hidden[k].append("bit_count")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "bit_length", M), Missing) and hasattr(v, "bit_length"):
            hidden[k].append("bit_length")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "capitalize", M), Missing) and hasattr(v, "capitalize"):
            hidden[k].append("capitalize")
    except NotImplementedError:
        pass


def probe10(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "casefold", M), Missing) and hasattr(v, "casefold"):
            hidden[k].append("casefold")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "center", M), Missing) and hasattr(v, "center"):
            hidden[k].append("center")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "clear", M), Missing) and hasattr(v, "clear"):
            hidden[k].append("clear")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "conjugate", M), Missing) and hasattr(v, "conjugate"):
            hidden[k].append("conjugate")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "copy", M), Missing) and hasattr(v, "copy"):
            hidden[k].append("copy")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "count", M), Missing) and hasattr(v, "count"):
            hidden[k].append("count")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "denominator", M), Missing) and hasattr(v, "denominator"):
            hidden[k].append("denominator")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "encode", M), Missing) and hasattr(v, "encode"):
            hidden[k].append("encode")
    except NotImplementedError:
        pass


def probe11(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "endswith", M), Missing) and hasattr(v, "endswith"):
            hidden[k].append("endswith")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "expandtabs", M), Missing) and hasattr(v, "expandtabs"):
            hidden[k].append("expandtabs")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "extend", M), Missing) and hasattr(v, "extend"):
            hidden[k].append("extend")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "find", M), Missing) and hasattr(v, "find"):
            hidden[k].append("find")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "format", M), Missing) and hasattr(v, "format"):
            hidden[k].append("format")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "format_map", M), Missing) and hasattr(v, "format_map"):
            hidden[k].append("format_map")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "from_bytes", M), Missing) and hasattr(v, "from_bytes"):
            hidden[k].append("from_bytes")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "fromhex", M), Missing) and hasattr(v, "fromhex"):
            hidden[k].append("fromhex")
    except NotImplementedError:
        pass


def probe12(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "fromkeys", M), Missing) and hasattr(v, "fromkeys"):
            hidden[k].append("fromkeys")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "get", M), Missing) and hasattr(v, "get"):
            hidden[k].append("get")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "hex", M), Missing) and hasattr(v, "hex"):
            hidden[k].append("hex")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "imag", M), Missing) and hasattr(v, "imag"):
            hidden[k].append("imag")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "index", M), Missing) and hasattr(v, "index"):
            hidden[k].append("index")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "insert", M), Missing) and hasattr(v, "insert"):
            hidden[k].append("insert")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "is_integer", M), Missing) and hasattr(v, "is_integer"):
            hidden[k].append("is_integer")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isalnum", M), Missing) and hasattr(v, "isalnum"):
            hidden[k].append("isalnum")
    except NotImplementedError:
        pass


def probe13(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "isalpha", M), Missing) and hasattr(v, "isalpha"):
            hidden[k].append("isalpha")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isascii", M), Missing) and hasattr(v, "isascii"):
            hidden[k].append("isascii")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isdecimal", M), Missing) and hasattr(v, "isdecimal"):
            hidden[k].append("isdecimal")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isdigit", M), Missing) and hasattr(v, "isdigit"):
            hidden[k].append("isdigit")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isidentifier", M), Missing) and hasattr(v, "isidentifier"):
            hidden[k].append("isidentifier")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "islower", M), Missing) and hasattr(v, "islower"):
            hidden[k].append("islower")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isnumeric", M), Missing) and hasattr(v, "isnumeric"):
            hidden[k].append("isnumeric")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isprintable", M), Missing) and hasattr(v, "isprintable"):
            hidden[k].append("isprintable")
    except NotImplementedError:
        pass


def probe14(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "isspace", M), Missing) and hasattr(v, "isspace"):
            hidden[k].append("isspace")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "istitle", M), Missing) and hasattr(v, "istitle"):
            hidden[k].append("istitle")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "isupper", M), Missing) and hasattr(v, "isupper"):
            hidden[k].append("isupper")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "items", M), Missing) and hasattr(v, "items"):
            hidden[k].append("items")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "join", M), Missing) and hasattr(v, "join"):
            hidden[k].append("join")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "keys", M), Missing) and hasattr(v, "keys"):
            hidden[k].append("keys")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "ljust", M), Missing) and hasattr(v, "ljust"):
            hidden[k].append("ljust")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "lower", M), Missing) and hasattr(v, "lower"):
            hidden[k].append("lower")
    except NotImplementedError:
        pass


def probe15(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "lstrip", M), Missing) and hasattr(v, "lstrip"):
            hidden[k].append("lstrip")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "maketrans", M), Missing) and hasattr(v, "maketrans"):
            hidden[k].append("maketrans")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "numerator", M), Missing) and hasattr(v, "numerator"):
            hidden[k].append("numerator")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "partition", M), Missing) and hasattr(v, "partition"):
            hidden[k].append("partition")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "pop", M), Missing) and hasattr(v, "pop"):
            hidden[k].append("pop")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "popitem", M), Missing) and hasattr(v, "popitem"):
            hidden[k].append("popitem")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "real", M), Missing) and hasattr(v, "real"):
            hidden[k].append("real")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "remove", M), Missing) and hasattr(v, "remove"):
            hidden[k].append("remove")
    except NotImplementedError:
        pass


def probe16(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "removeprefix", M), Missing) and hasattr(v, "removeprefix"):
            hidden[k].append("removeprefix")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "removesuffix", M), Missing) and hasattr(v, "removesuffix"):
            hidden[k].append("removesuffix")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "replace", M), Missing) and hasattr(v, "replace"):
            hidden[k].append("replace")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "reverse", M), Missing) and hasattr(v, "reverse"):
            hidden[k].append("reverse")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "rfind", M), Missing) and hasattr(v, "rfind"):
            hidden[k].append("rfind")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "rindex", M), Missing) and hasattr(v, "rindex"):
            hidden[k].append("rindex")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "rjust", M), Missing) and hasattr(v, "rjust"):
            hidden[k].append("rjust")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "rpartition", M), Missing) and hasattr(v, "rpartition"):
            hidden[k].append("rpartition")
    except NotImplementedError:
        pass


def probe17(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "rsplit", M), Missing) and hasattr(v, "rsplit"):
            hidden[k].append("rsplit")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "rstrip", M), Missing) and hasattr(v, "rstrip"):
            hidden[k].append("rstrip")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "setdefault", M), Missing) and hasattr(v, "setdefault"):
            hidden[k].append("setdefault")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "sort", M), Missing) and hasattr(v, "sort"):
            hidden[k].append("sort")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "split", M), Missing) and hasattr(v, "split"):
            hidden[k].append("split")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "splitlines", M), Missing) and hasattr(v, "splitlines"):
            hidden[k].append("splitlines")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "startswith", M), Missing) and hasattr(v, "startswith"):
            hidden[k].append("startswith")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "strip", M), Missing) and hasattr(v, "strip"):
            hidden[k].append("strip")
    except NotImplementedError:
        pass


def probe18(k: int, v: Any) -> None:
    try:
        if isinstance(getattr(v, "swapcase", M), Missing) and hasattr(v, "swapcase"):
            hidden[k].append("swapcase")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "title", M), Missing) and hasattr(v, "title"):
            hidden[k].append("title")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "to_bytes", M), Missing) and hasattr(v, "to_bytes"):
            hidden[k].append("to_bytes")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "translate", M), Missing) and hasattr(v, "translate"):
            hidden[k].append("translate")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "update", M), Missing) and hasattr(v, "update"):
            hidden[k].append("update")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "upper", M), Missing) and hasattr(v, "upper"):
            hidden[k].append("upper")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "values", M), Missing) and hasattr(v, "values"):
            hidden[k].append("values")
    except NotImplementedError:
        pass
    try:
        if isinstance(getattr(v, "zfill", M), Missing) and hasattr(v, "zfill"):
            hidden[k].append("zfill")
    except NotImplementedError:
        pass


for k in range(len(vals)):
    probe0(k, vals[k])
    probe1(k, vals[k])
    probe2(k, vals[k])
    probe3(k, vals[k])
    probe4(k, vals[k])
    probe5(k, vals[k])
    probe6(k, vals[k])
    probe7(k, vals[k])
    probe8(k, vals[k])
    probe9(k, vals[k])
    probe10(k, vals[k])
    probe11(k, vals[k])
    probe12(k, vals[k])
    probe13(k, vals[k])
    probe14(k, vals[k])
    probe15(k, vals[k])
    probe16(k, vals[k])
    probe17(k, vals[k])
    probe18(k, vals[k])
for k in range(len(kinds)):
    print(kinds[k], "hidden:", hidden[k])
print(isinstance(getattr(vals[2], "nosuch", M), Missing), isinstance(getattr(vals[4], "conjugate", M), Missing))
