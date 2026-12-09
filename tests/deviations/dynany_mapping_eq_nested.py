# pystachy: dynamic-any
# Remaining #803 gap: a mapping whose values are typed containers that no Any value holds (lists of
# strs), compared with a dict held as an Any value. No comparison pairs such a list with an Any
# value (a module that opts in also rejects dict[str, list[str]] == dict[Any, Any]), so this one
# raises the explicit unsupported-comparison TypeError, where CPython prints True. A mapping of
# lists of ints, which an Any value holds, compares item by item
# (tests/programs/inference/dynany_mapping_eq_list_values.py)
from collections import defaultdict
from typing import Any

groups: defaultdict[str, list[str]] = defaultdict(list)
groups["a"].append("x")
held: Any = groups
plain: Any = {"a": ["x"]}
print(held == plain)
