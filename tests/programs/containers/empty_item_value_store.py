# After d[k] = [], a store of a list that is not empty types the items, before any fill of one.
d = {}
d["a"] = []
d["b"] = ["x", "y"]
d["a"].append("z")
print(d)
