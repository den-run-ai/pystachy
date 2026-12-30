# error: empty_item_unfilled.py:4: error: cannot infer the type of 'd', an empty dict so far: annotate it (d: dict[K, V] = {})
# d[k] = [] shows nothing of what d holds, and no fill of d[k] follows to show it
d = {}
d["a"] = []
print(d)
