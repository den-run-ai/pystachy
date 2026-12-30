# d.update(m) of a dict that is empty so far: m's key and value types type d.
def merge(a, b):
    out = {}
    out.update(a)
    out.update(b)
    return out


print(merge({"x": 1}, {"y": 2, "x": 3}))
d = {}
d.update({7: "a"})
print(d)
