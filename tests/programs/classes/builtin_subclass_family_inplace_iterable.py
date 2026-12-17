# o += x and m |= x where o and m are a builtin family's union (a list or dict, or an object of a
# class deriving from it) and x is another iterable: a tuple, a range, an object with __iter__, a
# union of a list and a tuple, or a dict's key/value pairs. Each object changes in place (#2110)
from typing import Iterator


class Stack(list[int]):
    pass


class Reg(dict[str, int]):
    pass


class Two:
    def __iter__(self) -> Iterator[int]:
        return iter([7, 8])


def pick(i: int) -> list[int] | tuple[int, ...]:
    return [5] if i == 0 else (6, 6)


rows: list[list[int]] = []
rows.append([1])
rows.append(Stack([2]))
for i in range(2):
    row = rows[i]
    row += (3, 4)
    row += range(2)
    row += Two()
    row += pick(i)
    row *= 2
    print(row, type(row).__name__)
print(rows)

ms: list[dict[str, int]] = []
ms.append({"a": 1})
ms.append(Reg({"b": 2}))
for m in ms:
    m |= [("k", 5)]
    m |= {"j": 6}
    print(m, type(m).__name__)
print(ms)
