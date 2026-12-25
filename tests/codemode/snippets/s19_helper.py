import json
from codemode import call

def priority(issue: dict) -> int:
    for label in issue["labels"]:
        if label.startswith("p") and label[1:].isdigit():
            return int(label[1:])
    return 9

issues = json.loads(call("list_issues", "acme/app"))
for i in sorted(issues, key=priority):
    print(priority(i), i["title"])
