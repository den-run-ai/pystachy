import json
from codemode import call

raw = call("broken_json", "x")
try:
    data = json.loads(raw)
    print("items", len(data["items"]))
except json.JSONDecodeError as e:
    print("bad json:", e.msg)
