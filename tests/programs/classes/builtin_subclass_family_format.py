# Once one list or dict subclass object is stored among list[int] or dict[str, int] items,
# every container of such items holds the family's union (#1804). Formatting an item by an
# f-string field, str.format() or format() formats the member it holds: a plain list or dict
# as str() does, an object by its class, and a nonempty spec raises the member's TypeError.
class Stack(list[int]):
    pass


class Counts(dict[str, int]):
    pass


class Shown(list[int]):
    def __format__(self, spec: str) -> str:
        return "Shown<" + spec + ">"


stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))
stacks.append(Shown([2]))
groups: dict[str, dict[str, int]] = {"plain": {"y": 2}}
groups["sub"] = Counts(x=1)


def row_text(label: str, row: list[int]) -> str:
    return f"{label}={row}"


def report(gs: dict[str, dict[str, int]]) -> None:
    for name, g in gs.items():
        print(f"{name}: {g}", "{}".format(g), format(g), f"{g!r}")


table = [[1, 2], [3]]
for row in table:
    print(f"row {row}", "{}".format(row), format(row), f"{row!s}", f"{row!r:>10}|")
print("first: {0}".format(table[0]), format(table[1]), f"{table[0]}{table[1]}")
print(row_text("p", [4]), row_text("s", Stack([5])), row_text("t", table[0]))
for s in stacks:
    print(f"{s}", "{}".format(s), format(s), f"{s!r}", type(s).__name__)
print(f"{stacks[2]:abc}", format(stacks[2], "xy"), "{0:z}".format(stacks[2]))
report(groups)
report({"a": {"k": 1}, "b": {}})
made = [[i] for i in range(2)]
made.append(Stack([1, 2]))
print([f"{x}" for x in made], ["{}".format(x) for x in made], [format(x) for x in made])
for bad in [table[0], stacks[0], stacks[1]]:
    try:
        print(f"{bad:>8}")
    except TypeError as e:
        print("TypeError:", e)
for spec in ["", "x"]:
    try:
        print(format(groups["plain"], spec), format(groups["sub"], spec))
    except TypeError as e:
        print("TypeError:", e)
