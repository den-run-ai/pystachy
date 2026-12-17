class Stack(list[int]):
    pass


def show(label: str, row: list[int]) -> str:
    return f"{label}={row}"


def lines(rows: list[list[int]]) -> list[str]:
    return [show("r", r) for r in rows] + [f"{r!s}/{r!r}/{r}" for r in rows]


stacks: list[list[int]] = [[0]]
stacks.append(Stack([1]))
print(lines([[1, 2], [3]]), show("v", [4]))
by = {"k": [5, 6]}
print(f"{by['k']}", "{0}".format(by["k"]), "%s" % by["k"], str(by["k"]), f"{by}")
