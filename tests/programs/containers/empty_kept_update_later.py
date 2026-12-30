# update() with a dict that is typed only later shows nothing yet: the store after it types d.
m = {}
d = {}
d.update(m)
m["a"] = 1
d["b"] = 2
print(d, m)
