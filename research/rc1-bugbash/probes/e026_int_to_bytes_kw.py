import sys
n = 0x1234
print(n.to_bytes(length=2, byteorder="big"), n.to_bytes(2, byteorder="little"), n.to_bytes(4, sys.byteorder) == n.to_bytes(4, "little"))
print(int.from_bytes(bytes=b"\x12\x34", byteorder="big"))
