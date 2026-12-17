class Stack(list[int]):
    pass


sink: dict[str, list[int]] = {}


def widen() -> None:
    sink["s"] = Stack([9])


widen()

d = {"a": [1], "b": [2, 3]}
d["c"] = Stack([4])
d["a"].append(5)
d["c"] += [6]
print(d, {k: type(v).__name__ for k, v in d.items()})
v = d.pop("b")
print(v, d.get("zz"), d.get("c"), "c" in d, list(d.values()), sorted(d.items()))
e = dict(d)
e["a"].append(7)
print(d["a"], e == d, e is d, d.setdefault("q", [0]), d.setdefault("c", [99]))
merged = {**d, "z": Stack([1])}
print(merged, {k: type(v).__name__ for k, v in merged.items()})
