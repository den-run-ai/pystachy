class L(list[int]):
    pass
pairs: list[tuple[str, list[int]]] = [("a", L([1])), ("b", [2])]
for k, v in pairs:
    print(k, type(v).__name__, v)
d: dict[str, list[int]] = dict(pairs)
d["c"] = L([3])
print(d, {k: type(v).__name__ for k, v in d.items()})
d["a"].append(10)
print(pairs[0][1], d["a"] is pairs[0][1])
