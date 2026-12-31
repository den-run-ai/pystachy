from enum import IntEnum

class Op(IntEnum):
    SUB = 258

print(Op.SUB.to_bytes(2, "big"))
