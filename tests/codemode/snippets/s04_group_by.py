import json
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
by_author = {}
for i in issues:
    by_author.setdefault(i["author"], []).append(i["title"])
for author, titles in sorted(by_author.items()):
    print(author, len(titles), "; ".join(titles))
