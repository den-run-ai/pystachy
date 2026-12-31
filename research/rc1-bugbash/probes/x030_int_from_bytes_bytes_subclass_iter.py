data = bytes(range(1, 9))
for order in ("big", "little"):
    print(int.from_bytes(data[:4], order), int.from_bytes(data[4:], order, signed=True))
print([int.from_bytes(data[i:i + 2], "big") for i in range(0, 8, 2)])
