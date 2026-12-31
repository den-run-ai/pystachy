b = (-1).to_bytes(16, "big", signed=True)
print(b.hex(), int.from_bytes(b, "big", signed=True))
print(int.from_bytes(b"\xff" * 12 + b"\xfe", "big", signed=True))
print((-2).to_bytes(10, "little", signed=True).hex())
