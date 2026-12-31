n = 2**63 - 1
print(n.to_bytes(8, "big").hex(), n.to_bytes(8, "little", signed=True).hex(), n.to_bytes(12, "big").hex())
