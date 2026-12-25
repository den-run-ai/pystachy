import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
open_authors = {i["author"] for i in issues if i["state"] == "open"}
closed_authors = {i["author"] for i in issues if i["state"] == "closed"}
print(sorted(open_authors - closed_authors), sorted(open_authors | closed_authors))
