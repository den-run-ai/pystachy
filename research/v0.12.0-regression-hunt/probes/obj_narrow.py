def describe(x: object) -> str:
    if isinstance(x, int):
        return "int " + str(x + 1)
    if isinstance(x, str):
        return "str " + x.upper()
    if isinstance(x, list):
        return "list " + str(len(x))
    if x is None:
        return "none"
    return "other " + repr(x)
for v in [1, "a", [1, 2], None, 2.5, True]:
    print(describe(v))
