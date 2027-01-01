# bool.from_bytes(), int's class method, which gives bool() of the number (#2300).
print(bool.from_bytes(b"\x01", "big"))
print(bool.from_bytes(b"\x00\x00", "little"), bool.from_bytes(b"\x02", byteorder="big"))
print(type(bool.from_bytes(b"\x00", "big")).__name__, bool.from_bytes(b"\xff", "big", signed=True))
x = bool.from_bytes(bytes([0, 1]))
print(x, x + 1, bool.from_bytes(b""))
