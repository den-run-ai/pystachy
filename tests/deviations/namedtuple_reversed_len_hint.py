# Documented deviation (docs/language/compatibility.md#containers-and-evaluation-order):
# reversed() of a NamedTuple whose class defines __len__ but not __reversed__ calls that
# __len__ once. CPython's list(), tuple() and sorted() call it again for the reversed object's
# length hint, so CPython prints "len" twice before each line here; the items are the same.
from typing import NamedTuple


class Row(NamedTuple):
    a: int
    b: int
    c: int

    def __len__(self) -> int:
        print("len")
        return 2


r = Row(1, 2, 3)
print(list(reversed(r)))
print(tuple(reversed(r)))
print(sorted(reversed(r)))
