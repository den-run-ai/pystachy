import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
result = {}
for login in sorted({i["author"] for i in issues}):
    user = json.loads(call("get_user", login))
    result[login] = {"name": user["name"], "followers": user["followers"]}
print(json.dumps(result))
