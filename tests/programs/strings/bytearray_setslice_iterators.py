# A typed bytearray's slice takes a generator expression, range() or reversed() one item at a
# time, each checked before the next is asked for, also where a call gives the bytearray.
def value(x: int) -> int:
    print("value", x)
    return x


def get(b: bytearray) -> bytearray:
    print("get")
    return b


class Box:
    def __init__(self) -> None:
        self.data = bytearray(b"xyz")


ba = bytearray(b"xyz")
try:
    get(ba)[:] = (value(x) for x in [300, 65])
except ValueError as e:
    print("call", e, ba)
get(ba)[1:2] = (value(x) for x in [66, 67])
print("call", ba)
box = Box()
try:
    box.data[:] = (value(x) for x in [65, 256])
except ValueError as e:
    print("attr", e, box.data)
ba[:1] = range(65, 67)
print("range", ba)
ba[:2] = reversed(b"AB")
print("reversed", ba)
get(ba)[2:] = range(48, 50)
print("call range", ba)
