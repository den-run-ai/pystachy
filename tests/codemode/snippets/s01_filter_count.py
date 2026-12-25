import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
open_issues = [i for i in issues if i["state"] == "open"]
print(f"{len(open_issues)} open of {len(issues)}")
for i in open_issues:
    print(f"#{i['id']}: {i['title']}")
