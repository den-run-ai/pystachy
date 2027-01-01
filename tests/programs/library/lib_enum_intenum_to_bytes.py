# An IntEnum member's to_bytes(), int's method of its value (#2301).
from enum import IntEnum


class Op(IntEnum):
    SUB = 258
    NEG = -2


print(Op.SUB.to_bytes(2, "big"))
print(Op.SUB.to_bytes(2, byteorder="little"), Op.NEG.to_bytes(1, signed=True), Op.SUB.to_bytes(length=4))
for m, n in [(Op.SUB, 1), (Op.NEG, 1)]:
    try:
        m.to_bytes(n)
    except OverflowError as e:
        print("OverflowError", e)


def pack(n: int) -> bytes:
    return n.to_bytes(2, "big")


print(pack(Op.SUB), pack(3))
