import json
from dataclasses import dataclass
from codemode import call

@dataclass
class Issue:
    id: int
    title: str
    comments: int

issues = [Issue(i["id"], i["title"], i["comments"]) for i in json.loads(call("list_issues", "acme/app"))]
busiest = max(issues, key=lambda i: i.comments)
print(busiest)
