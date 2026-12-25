import json
import statistics
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
counts = [i["comments"] for i in issues]
print(statistics.mean(counts), statistics.median(counts), max(counts))
