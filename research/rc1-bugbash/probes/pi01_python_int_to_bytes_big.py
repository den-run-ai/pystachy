# pystachy: python-int
n = 2**100 + 12345
b = n.to_bytes(16, "big")
print(b.hex(), int.from_bytes(b, "big") == n, int.from_bytes(b, "little"))
