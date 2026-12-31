from enum import IntEnum

class Op(IntEnum):
    ADD = 1
    SUB = 258

print(Op.SUB.to_bytes(2, "big"), Op.ADD.to_bytes(), int.from_bytes(Op.SUB.to_bytes(2, "big"), "big") == Op.SUB)
