import json
from itertools import groupby
from codemode import call

issues = sorted(json.loads(call("list_issues", "acme/app")), key=lambda i: i["state"])
for state, group in groupby(issues, key=lambda i: i["state"]):
    print(state, [i["id"] for i in group])
