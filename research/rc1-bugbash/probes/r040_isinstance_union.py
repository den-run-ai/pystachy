def describe(x: int | str | list[int]) -> str:
    if isinstance(x, int):
        return "int"
    elif isinstance(x, str):
        return "str:" + x
    return f"list of {len(x)}"

print(describe(1), describe("a"), describe([1, 2]))
