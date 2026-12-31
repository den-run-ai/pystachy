n = -(2**62) * 2
print(n.to_bytes(8, "big", signed=True).hex(), n.to_bytes(9, "big", signed=True).hex())
try:
    n.to_bytes(8, "big")
except OverflowError as e:
    print("OverflowError", e)
