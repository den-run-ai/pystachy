import json
from collections import Counter
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
labels = Counter()
for i in issues:
    for label in i["labels"]:
        labels[label] += 1
for label, n in labels.most_common(3):
    print(label, n)
