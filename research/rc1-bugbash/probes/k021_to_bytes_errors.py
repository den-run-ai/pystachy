for args in [(-1, 2, False), (256, 1, False), (0, 0, False)]:
    n, length, signed = args
    try:
        print(n.to_bytes(length, "big", signed=signed))
    except OverflowError as e:
        print("OverflowError", e)
try:
    (5).to_bytes(2, "middle")
except ValueError as e:
    print("ValueError", e)
