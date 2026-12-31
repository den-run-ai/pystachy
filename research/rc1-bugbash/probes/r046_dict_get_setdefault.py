d: dict[str, list[int]] = {}
d.setdefault("a", []).append(1)
d.setdefault("a", []).append(2)
print(d, d.get("b"), d.get("b", [0]))
