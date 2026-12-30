# update() with an empty dict shows nothing of what d holds: the store after it types it.
d = {}
d.update({})
d["b"] = 2
print(d)
