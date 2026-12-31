import json

data = {"a": [1, 2, {"b": None}], "c": "x", "d": 1.5, "e": True}
s = json.dumps(data, sort_keys=True)
print(s)
print(json.loads(s) == data, json.dumps([1, "two"], indent=1))
