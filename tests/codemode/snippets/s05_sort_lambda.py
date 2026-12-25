import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
ranked = sorted(issues, key=lambda i: i["comments"], reverse=True)
for i in ranked[:3]:
    print(i["comments"], i["title"])
