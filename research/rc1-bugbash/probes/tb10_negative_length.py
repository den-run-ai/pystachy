try:
    (1).to_bytes(-1, "big")
except ValueError as e:
    print("ValueError", e)
try:
    int.from_bytes(b"\x01", "sideways")
except ValueError as e:
    print("ValueError", e)
