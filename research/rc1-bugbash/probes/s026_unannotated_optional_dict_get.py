def lookup(d, k):
    v = d.get(k)
    if v is None:
        return "missing"
    return f"found {v + 1}"

print(lookup({"a": 1}, "a"), lookup({"a": 1}, "b"))
