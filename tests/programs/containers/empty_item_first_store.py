# d[k] = [] as the first use of an empty dict, before any read: the fill of d[k] that follows
# gives d its type.
d = {}
d["a"] = []
d["a"].append(1)
d["a"].insert(0, 2)
print(d, len(d["a"]))
