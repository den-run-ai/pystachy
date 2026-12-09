# pystachy: dynamic-any
# Documented deviation (docs/language/compatibility.md#dynamic-any-opt-in-prototype): in x | d of
# a dict x held as an Any value and a typed dict d, such as a dict[str, int], a key's __eq__ that
# adds a key to d while the merge reads it raises RuntimeError "dictionary changed size during
# iteration", where CPython's message is "dict mutated during update". A change to one of d's
# values is read as CPython reads it (tests/programs/inference/dynany_typed_dict_or_live.py).
# CPython prints "RuntimeError dict mutated during update" and {'a': 1, 'b': 2, 'c': 5}.
from typing import Any

d: dict[str, int] = {"a": 1, "b": 2}


class Key:
    def __hash__(self) -> int:
        return hash("a")

    def __eq__(self, other: object) -> bool:
        d["c"] = 5
        return False


x: Any = {Key(): 0}
try:
    r = x | d
    print(len(r))
except RuntimeError as e:
    print("RuntimeError", e)
print(d)
