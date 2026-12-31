for n in [-1, -128, 127, -129]:
    try:
        print(n, n.to_bytes(1, "little", signed=True))
    except OverflowError as e:
        print("OverflowError", e)
print(int.from_bytes(b"\xff\xfe", "big", signed=True))
