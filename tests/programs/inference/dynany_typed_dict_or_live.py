# pystachy: dynamic-any
# x | d of a dict held as an Any value and a typed dict on its right merges d's items into a copy
# of x's dict one by one, each read where the merge reaches it, as CPython's dict_merge does: a
# key's __eq__ that changes one of d's values during the merge is seen. With d on the left, d is
# copied before the merge, as CPython copies it, and the change is not seen (#1945). (CPython's
# probes may compare a key more than once, as its str hashes' seed places them: __eq__ sets the
# value and records what it compared, the same however many times it runs)
from typing import Any

d: dict[str, int] = {"a": 1, "b": 2}
calls: set[str] = set()


class Key:
    def __init__(self, name: str) -> None:
        self.name = name

    def __hash__(self) -> int:
        return hash("a")

    def __eq__(self, other: object) -> bool:
        calls.add(self.name + " == " + str(other))
        d["b"] = 99
        return False

    def __repr__(self) -> str:
        return "Key(" + self.name + ")"


x: Any = {Key("x"): 0, "z": 26}
r = x | d
print(r, d, sorted(calls))
d["b"] = 2
calls.clear()
y: Any = {Key("y"): 0}
s = d | y
print(s, d, sorted(calls))
d["b"] = 2
calls.clear()
e: Any = {}
print(e | d, d, sorted(calls), x)
