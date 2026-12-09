# pystachy: dynamic-any
# pystachy: python-int
# An Any query's __eq__ that rebuilds a set of 8 slots, which CPython's set_lookkey keeps as the
# same table: an element past 64 bits added back in its slot is the one compared (its Mpz), and
# another one there makes the lookup start again.
from typing import Any

wide = 2 ** 70


class Query:
    def __init__(self, name: str, value: int, table: set[int], action: int) -> None:
        self.name = name
        self.value = value
        self.table = table
        self.action = action

    def __hash__(self) -> int:
        print("hash", self.name)
        return hash(self.value)

    def __eq__(self, other: Any) -> bool:
        action = self.action
        self.action = 0
        print("eq", self.name, other == self.value, action)
        if action != 0:
            self.table.clear()
            self.table.add(self.value if action == 1 else self.value + action - 1)
        return other == self.value


small: set[int] = {wide}
query: Any = Query("same", wide, small, 1)
print("same element", query in small, sorted(small) == [wide])
small = {wide}
query = Query("other", wide, small, 9)
print("other element", query in small, sorted(small) == [wide + 8])
entries: dict[int, int] = {wide: 1, 1: 2}
for q in [wide, float(wide), wide + 1, 1, True, None]:
    key: Any = q
    print(key in entries, entries.get(key, 0), key in {wide, 1}, key in small)
