import json

def f():
    xs = [1, 2]
    xs.append(2.5)
    print(json.dumps(xs))
    d = {"a": 1}
    d["b"] = 0.5
    print(json.dumps(d))

f()
