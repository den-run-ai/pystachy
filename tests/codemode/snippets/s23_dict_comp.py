import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
titles = {i["id"]: i["title"] for i in issues if i["state"] == "open"}
for k, v in sorted(titles.items()):
    print(k, v)
