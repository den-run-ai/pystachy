import json
from codemode import call

w = json.loads(call("weather", "Paris"))
summary = {"city": w["city"], "max": max(d["hi"] for d in w["forecast"]), "days": [d["day"] for d in w["forecast"]]}
print(json.dumps(summary, indent=2))
