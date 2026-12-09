# pystachy: dynamic-any
# A mapping of typed lists of ints, which an Any value holds, compared with a dict held as an Any
# value (#1996, once tests/deviations/dynany_mapping_eq_nested.py): item by item, as CPython's
# dict_equal compares them, in both orders, by != too, and from a typed dict
from collections import defaultdict
from typing import Any

groups: defaultdict[str, list[int]] = defaultdict(list)
groups["a"].append(1)
held: Any = groups
plain: Any = {"a": [1]}
other: Any = {"a": [2]}
print(held == plain, plain == held, held != plain)
print(held == other, other == held, held != other)
typed: dict[str, list[int]] = {"a": [1]}
print(typed == plain, plain == typed, typed != other, other != typed)
