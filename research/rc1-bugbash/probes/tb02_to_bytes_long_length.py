b = (1).to_bytes(20, "big")
print(len(b), b[-1], b[:3])
c = (258).to_bytes(16, "little")
print(c[:3], len(c), c.hex())
