# error: mapping patterns require a dict subject, got Any
# pystachy: dynamic-any
# CPython: map. A dynamic Any subject may hold a mapping that is no dict (a mapping proxy), which a
# dict test would miss: mapping patterns of Any subjects are not supported yet
from typing import Any


def f(v: Any) -> str:
    match v:
        case {"a": x}:
            return "map"
    return "no"


print(f({"a": 1}))
