import json
from datetime import datetime
from codemode import call

issues = json.loads(call("list_issues", "acme/app"))
dates = [datetime.fromisoformat(i["created"]) for i in issues]
span = max(dates) - min(dates)
print(span.days, "days between first and last")
print(min(dates).strftime("%Y-%m-%d"))
