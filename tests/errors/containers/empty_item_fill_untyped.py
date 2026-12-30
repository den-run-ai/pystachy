# error: empty_item_fill_untyped.py:4: error: cannot infer the type of 'd', an empty dict so far: annotate it (d: dict[K, V] = {})
# the fill of d["k"] appends a loop variable that is not bound yet where d is first read
d = {}
if "k" not in d:
    d["k"] = []
for w in ["a", "b"]:
    d["k"].append(w)
print(d)
