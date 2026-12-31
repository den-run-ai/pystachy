print((0).to_bytes(0, "big"), (0).to_bytes(0, "little", signed=True))
for n in [1, -1]:
    try:
        print(n.to_bytes(0, "big", signed=True))
    except OverflowError as e:
        print("OverflowError", e)
