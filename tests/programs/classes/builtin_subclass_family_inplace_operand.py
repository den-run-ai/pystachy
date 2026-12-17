# o += x and m |= x where o and m are a builtin family's union (a list or dict, or an object of a
# class deriving from it) and x is of the same family: o += o, m |= m, another union, an object of
# the subclass and an optional one. Each object changes in place, keeping its class, as list.extend
# and dict.update read the right operand's items (#2119, #2110)


class Stack(list[int]):
    pass


class Reg(dict[str, int]):
    pass


def maybe(i: int) -> Stack | None:
    return Stack([4]) if i == 0 else None


rows: list[list[int]] = []
rows.append([1])
rows.append(Stack([2]))
keep = rows[1]
for row in rows:
    row += row
    print(row, type(row).__name__)
print(rows, keep is rows[1])

others: list[list[int]] = []
others.append(Stack([5]))
others.append([6])
for i in range(2):
    a = rows[i]
    a += others[i]
    a += Stack([9])
    print(a, type(a).__name__)
print(rows, others)

try:
    for i in range(2):
        r = rows[i]
        r += maybe(i)
        print(r)
except TypeError as e:
    print("TypeError:", e)
print(rows)

ms: list[dict[str, int]] = []
ms.append({"a": 1})
ms.append(Reg({"b": 2}))
mkeep = ms[1]
for m in ms:
    m |= m
    print(m, type(m).__name__)
src: list[dict[str, int]] = []
src.append(Reg({"c": 3}))
src.append({"d": 4})
for i in range(2):
    d = ms[i]
    d |= src[i]
    d |= Reg({"z": 0})
    print(d, type(d).__name__)
print(ms, mkeep is ms[1])
