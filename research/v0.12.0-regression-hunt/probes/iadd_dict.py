class Stack(list[int]):
    pass


d = {"a": [1]}
d["c"] = Stack([4])
s = d["c"]
d["c"] += [6]
print(type(d["c"]).__name__, d["c"] is s, s)
