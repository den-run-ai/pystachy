import json
data = json.loads('{"a": [1, 2.5, "x", null, true], "b": {"c": {}}}')
print(data, type(data["a"][1]).__name__)
data["a"].append({"d": 1})
print(json.dumps(data, sort_keys=True), json.dumps(data, indent=2)[:30])
print(json.loads("[1e5, -0.0, 12345678901234567890]"))
