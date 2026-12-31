import array
for code, vals in [("b", [127, -128]), ("B", [0, 255]), ("h", [-32768]), ("i", [2**31 - 1])]:
    print(code, array.array(code, vals).tolist())
for code, v in [("b", 128), ("B", -1), ("h", 40000), ("I", -1)]:
    try:
        array.array(code, [v])
    except OverflowError as e:
        print(code, "OverflowError", e)
