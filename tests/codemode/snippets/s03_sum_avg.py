import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
total = sum(i["comments"] for i in issues)
avg = total / len(issues)
print(f"total={total} avg={avg:.2f}")
