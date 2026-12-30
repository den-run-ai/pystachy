# A module global dict read before the function that fills it is compiled: add() stores an empty
# list in it and then appends, which shows what REG holds, so add() is compiled first for it.
REG = {}


def add(k: str, v: int) -> None:
    if k not in REG:
        REG[k] = []
    REG[k].append(v)


print(REG)
add("a", 1)
print(REG)
