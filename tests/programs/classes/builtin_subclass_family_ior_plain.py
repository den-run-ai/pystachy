# Once one dict subclass object is stored among dict[str, int] items, every container of such
# items holds the family's union (#1804), also containers that never hold a subclass object.
# |= on a plain dict read from one updates that dict in place (dict.__ior__), through a loop
# variable, a local, an item, a parameter and a dict's value, and += and *= on a plain list
# from a list family's container extend and repeat it in place.
class Bag(dict[str, int]):
    pass


class Stack(list[int]):
    pass


def merge(target: dict[str, int], extra: dict[str, int]) -> None:
    target |= extra


def grow(row: list[int]) -> None:
    row += [0]
    row *= 2


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag())
stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))

configs = [{"k": 1}, {}]
for c in configs:
    c |= {"debug": 0}
first = configs[0]
first |= {"x": 9}
configs[1] |= {"i": 1}
print(configs, first is configs[0])
for c in configs:
    merge(c, {"m": 2})
table = {"x": {"k": 1}}
for name in table:
    t = table[name]
    t |= {"n": 3}
print(configs, table)
rows = [[1], [2, 3]]
for r in rows:
    r += [9]
    r *= 2
head = rows[0]
head += [5]
rows[1] += [6]
grow(rows[1])
print(rows, head is rows[0], stacks)
