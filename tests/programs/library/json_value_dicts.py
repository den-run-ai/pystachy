# A dict made of json.loads() values: a display, a comprehension, a merge and the calls that
# store into it hold JSONValue values, and each store passes the typed-IR check (#2261: the
# check compared the name of the recursive type with the type's own union as text, and warned
# about a dict display of such values). jsonmixed's displays hold other values beside them.
import json

import jsonmixed

w = json.loads('{"city": "Paris", "hi": [9, 11], "meta": {"ok": true, "n": null}}')

one = {"k": w["city"]}
print(json.dumps(one))

several = {"k": w["city"], "n": None, "l": w["hi"], "d": w["meta"]}
print(json.dumps(several))

copied = {k: v for k, v in w.items()}
print(json.dumps(copied), len(copied))

one["n"] = w["hi"]
one.setdefault("z", w["meta"])
one.update({"y": w["city"]})
print(json.dumps(one), json.dumps(one.get("nope", w["city"])), json.dumps(one.pop("n", None)))

held = {"k": w["hi"]}
held["k"] = [w["city"]]
print(json.dumps(held))

merged = {"k": w["city"]} | {"m": w["hi"]}
merged |= {"w": w}
print(json.dumps(merged))

spread = {**{"k": w["city"]}, "m": w["meta"]}
print(json.dumps(spread))

zipped = dict(zip(["a", "b"], [w["city"], w["hi"]]))
print(json.dumps(zipped))

print(jsonmixed.summary('{"city": "Oslo"}'))
print(jsonmixed.mixed('{"city": "Bergen"}'))
