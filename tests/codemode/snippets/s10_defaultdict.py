import json
from collections import defaultdict
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
comments = defaultdict(int)
for i in issues:
    comments[i["state"]] += i["comments"]
print(dict(comments))
