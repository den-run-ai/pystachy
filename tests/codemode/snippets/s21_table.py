import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
print(f"{'ID':<4}{'STATE':<8}{'TITLE'}")
for i in issues:
    print(f"{i['id']:<4}{i['state']:<8}{i['title']}")
