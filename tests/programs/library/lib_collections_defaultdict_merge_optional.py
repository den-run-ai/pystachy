# A defaultdict of Optional[int] values takes a dict of int values: update(), |= and both sides
# of | (key by key, as the dict's type is not the defaultdict's)
from collections import defaultdict
from typing import Optional


def optional_values() -> None:
    d: dict[str, int] = {"a": 1}
    dd: defaultdict[str, Optional[int]] = defaultdict(lambda: None)
    dd.update(d)
    dd |= d
    print(sorted(dd.items()), dd["missing"])
    print(sorted((dd | d).items()), sorted((d | dd).items()))


optional_values()
