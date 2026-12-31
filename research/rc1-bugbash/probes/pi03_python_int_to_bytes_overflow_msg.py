# pystachy: python-int
for n, length in [(2**64, 8), (-(2**63) - 1, 8), (2**63, 8)]:
    try:
        print(n.to_bytes(length, "big", signed=True).hex())
    except OverflowError as e:
        print("OverflowError", e)
