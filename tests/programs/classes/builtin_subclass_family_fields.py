# A field given an item of a builtin family's container holds the family's union (#1804): +=,
# *= and |= on the field, and on an item of a list field, change that list or dict in place,
# a plain one or a subclass object, and formatting the field formats the value it holds.
class Stack(list[int]):
    pass


class Bag(dict[str, int]):
    pass


class Holder:
    def __init__(self, d: dict[str, int], row: list[int]) -> None:
        self.d = d
        self.row = row
        self.rows = [row]


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag(b=2))
stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))
cfg = [{"k": 1}]
rows = [[5]]
h = Holder(cfg[0], rows[0])
h.d |= {"m": 2}
h.row += [6]
h.rows[0] *= 2
g = Holder(bags[1], stacks[1])
g.d |= {"n": 3}
g.row += [7]
print(cfg, rows, h.d is cfg[0], h.row is rows[0], bags, stacks, g.d is bags[1], g.row is stacks[1])
print(f"{h.d} {h.row} {g.d} {g.row}", "{}|{}".format(h.rows[0], g.rows[0]), format(g.d), type(g.d).__name__)
