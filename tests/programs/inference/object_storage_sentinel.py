# A program that calls object() for a sentinel also stores values of any type where object is
# annotated: the sentinel is one of those values, which 'is' finds
MISSING = object()


def lookup(table: dict[str, object], key: str) -> object:
    return table.get(key, MISSING)


items: list[object] = [MISSING, 1, "a"]
print(items[0] is MISSING, items[1] == 1, items[2] is MISSING)
table: dict[str, object] = {"a": 1, "b": None}
for k in ["a", "b", "c"]:
    v = lookup(table, k)
    print(k, v is MISSING, v is None, v == 1)
slot: object = 5
print(slot, slot is MISSING)
slot = MISSING
print(slot is MISSING)
