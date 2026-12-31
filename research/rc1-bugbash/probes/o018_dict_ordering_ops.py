d = {"b": 1, "a": 2}
d["c"] = 3
del d["b"]
d["b"] = 4
print(list(d), d.pop("a"), d.popitem(), d)
print({**d, "z": 0} | {"c": 9})
