# pystachy: dynamic-any
# An Any query of a dict[int, ...] or a set[int] of 64-bit ints: every kind of query, unequal
# ints of one hash, long probe runs, and an __eq__ that rebuilds a set's table of 8 slots, which
# CPython's set_lookkey keeps as the same table (its smalltable): only the slot compared decides.
from typing import Any

low = -9223372036854775807 - 1
keys = [0, 1, -1, -2, 7, 2 ** 61 - 1, 2 ** 61, low, 9223372036854775807, 1 << 40, 3 << 40]
entries: dict[int, str] = {}
elements: set[int] = set()
for k in keys:
    entries[k] = str(k)
    elements.add(k)
queries: list[Any] = [0, 1, -1, -2, -3, True, False, 0.0, -0.0, 1.0, -1.0, 7.5, 2.0 ** 61, 2.0 ** 63,
                      -(2.0 ** 63), float("inf"), float("nan"), None, "1", (1,), 2 ** 61 - 1, low,
                      frozenset([1])]
for q in queries:
    print(repr(q), q in entries, q in elements, entries.get(q, "-"))
key: Any = 2 ** 61 - 1
print(entries[key], entries.pop(key), key in entries, entries.pop(key, "gone"))
elements.remove(key)
elements.discard(key)
print(key in elements, len(elements))
container: Any = {1}
print(container in elements)
try:
    print(container in entries)
except TypeError as error:
    print("TypeError", str(error))

# Ints that share their low bits make long probe runs in both tables.
wide_entries: dict[int, int] = {}
wide_elements: set[int] = set()
for i in range(1, 300):
    wide_entries[i << 30] = i
    wide_elements.add(i << 30)
hits = 0
floats = 0
for i in range(0, 320):
    number: Any = i << 30
    fraction: Any = float(i << 30)
    if number in wide_entries and number in wide_elements:
        hits += 1
    if fraction in wide_entries and fraction in wide_elements and wide_entries[fraction] == i:
        floats += 1
print("runs", hits, floats)


class Query:
    def __init__(self, name: str, value: int) -> None:
        self.name = name
        self.value = value
        self.action = ""
        self.table: set[int] = set()

    def __hash__(self) -> int:
        print("hash", self.name)
        return hash(self.value)

    def __eq__(self, other: Any) -> bool:
        action = self.action
        self.action = ""
        print("eq", self.name, other, action)
        if action == "same":
            self.table.clear()
            self.table.add(self.value)
        elif action == "other":
            self.table.clear()
            self.table.add(self.value + 8)
        return other == self.value


empty_entries: dict[int, str] = {}
empty_elements: set[int] = set()
probe: Any = Query("empty", 5)
print(probe in empty_entries, probe in empty_elements)

small: set[int] = {5}
same = Query("same", 5)
same.table = small
same.action = "same"
query: Any = same
print("same element", query in small, sorted(small))

small = {5}
other = Query("other", 5)
other.table = small
other.action = "other"
query = other
print("other element", query in small, sorted(small))
