# pystachy: python-int
b = b"\xff" * 8
print(int.from_bytes(b, "big"), int.from_bytes(b, "big", signed=True), int.from_bytes(b"\x80" + bytes(7), "big"))
