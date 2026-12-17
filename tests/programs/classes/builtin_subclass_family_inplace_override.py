# In a builtin family whose union holds an object of a class that overrides __iadd__ or
# __ior__, x += y and x |= y call that override for such an object, and list's or dict's own
# in-place method for a plain list or dict and for an object of a class that defines none:
# each changes its object in place, which the name and the container keep (#2110, #2119).
class Loud(list[int]):
    def __iadd__(self, other: list[int]) -> "Loud":
        print("Loud.__iadd__", other)
        self.extend(other)
        return self


class Stack(list[int]):
    pass


class Keyed(dict[str, int]):
    def __ior__(self, other: dict[str, int]) -> "Keyed":
        print("Keyed.__ior__", other)
        self.update(other)
        return self


class Bag(dict[str, int]):
    pass


rows: list[list[int]] = [[1]]
rows.append(Loud([2]))
rows.append(Stack([3]))
kept = list(rows)
for r in rows:
    r += [4]
print(rows, [type(r).__name__ for r in rows], len(rows) == len(kept) and all(rows[i] is kept[i] for i in range(len(rows))))
maps: list[dict[str, int]] = [{"a": 1}]
maps.append(Keyed(b=2))
maps.append(Bag(c=3))
held = list(maps)
for m in maps:
    m |= {"d": 4}
print(maps, [type(m).__name__ for m in maps], len(maps) == len(held) and all(maps[i] is held[i] for i in range(len(maps))))
other = [{"x": 1}, {}]
for o in other:
    o |= {"y": 2}
lines = [[0], []]
for line in lines:
    line += [5]
print(other, lines)
