for src in ([1, 256], [-1], (0, 255)):
    try:
        print(int.from_bytes(src, "big"))
    except ValueError as e:
        print("ValueError", e)
