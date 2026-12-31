for n in [-2**63, 2**63 - 1, -5, 5]:
    b = n.to_bytes(8, "little", signed=True)
    print(int.from_bytes(b, "little", signed=True) == n, b[0], b[7])
