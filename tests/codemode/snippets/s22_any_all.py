import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
print(any(i["comments"] > 10 for i in issues), all(i["state"] == "open" for i in issues))
