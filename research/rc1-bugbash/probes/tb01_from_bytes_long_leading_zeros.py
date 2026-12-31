print(int.from_bytes(b"\x00" * 50 + b"\x01", "big"))
print(int.from_bytes(b"\x01" + b"\x00" * 50, "little"))
print(int.from_bytes(bytes(9), "big"), int.from_bytes(bytes(100), "little", signed=True))
