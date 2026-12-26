# Generator expressions made in a loop each read a parameter where they run: one bound again after
# the loop holds the new value for all of them (#2265). The loop's variable is read where each
# expression is, in its first iterable.
from collections.abc import Iterator


def made_in_loop(n: int) -> list[int]:
    gs: list[Iterator[int]] = []
    for i in range(2):
        gs.append(x + n for x in range(i, i + 2))
    n = 100
    out: list[int] = []
    for g in gs:
        out.extend(g)
    return out


print(made_in_loop(5))
