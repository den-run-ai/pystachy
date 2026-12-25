# A closed union's member, which a test narrows the union to, as an item of a tuple built in
# place: the tuple's item slot takes the member's payload as it is (#1360: the IR check
# read an int's payload as no item of the tuple).


def pair(x: int | str) -> int:
    if isinstance(x, int):
        t = (x, x)
        return t[0] + t[1]
    return len(x)


def shown(x: int | str, y: float | None) -> str:
    if isinstance(x, int) and y is not None:
        return str((x, y))
    return "other"


def mixed(z: int | float | str) -> str:
    if isinstance(z, float):
        t = (z, 1.5)
        return repr(t)
    if isinstance(z, int):
        u = (1, z, z + 1)
        return repr(u)
    return z


def keyed(x: int | str, seen: dict[tuple[int, int], str]) -> str:
    if isinstance(x, int):
        key = (x, -x)
        if key not in seen:
            seen[key] = "new"
            return "added"
        return seen[key]
    return x


def swapped(x: int | str, y: int | str) -> tuple[int, int]:
    if isinstance(x, int) and isinstance(y, int):
        a, b = (y, x)
        return (a, b)
    return (0, 0)


def looped(values: list[int | str]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for position, value in enumerate(values):
        if isinstance(value, int):
            out.append((position, value))
    return out


print(pair(3), pair("abcd"))
print(shown(3, 1.5), shown("a", 1.5), shown(3, None))
print(mixed(2.5), mixed(7), mixed("s"))
seen: dict[tuple[int, int], str] = {}
print(keyed(4, seen), keyed(4, seen), keyed("k", seen), sorted(seen))
print(swapped(1, 2), swapped("a", 2), swapped(1, "b"))
print(looped([5, "x", 7, "y", -1]))
