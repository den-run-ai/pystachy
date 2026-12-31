from collections import Counter, OrderedDict

c = Counter("mississippi")
print(c.most_common(2), c["s"], c["z"])
od: OrderedDict[str, int] = OrderedDict()
od["x"] = 1
od["y"] = 2
od.move_to_end("x")
print(list(od.items()))
