import json
from codemode import call

logs = call("search_logs", "ERROR").splitlines()
report = {"lines": len(logs), "errors": [l for l in logs if " ERROR " in l], "ok": False, "ratio": 0.6}
print(json.dumps(report))
