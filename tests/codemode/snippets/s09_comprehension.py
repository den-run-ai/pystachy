import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
bugs = [i["title"].upper() for i in issues if "bug" in i["labels"] or i["comments"] > 5]
print(bugs)
