class Counts(dict[str, int]):
    pass


def report(groups: dict[str, dict[str, int]]) -> None:
    for name, g in groups.items():
        print(f"{name}: {g}")


seen: dict[str, dict[str, int]] = {"plain": {"y": 2}}
seen["all"] = Counts()
seen["all"]["x"] = 1
report({"a": {"k": 1}, "b": {}})
print(len(seen))
