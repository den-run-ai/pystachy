users = [{"name": "a", "tags": ["x", "y"]}, {"name": "b", "tags": []}]
print([u["name"] for u in users if u["tags"]])
print(sum(len(u["tags"]) for u in users))
