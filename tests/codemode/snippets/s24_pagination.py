import json
from codemode import call

items = []
page = 1
while True:
    batch = json.loads(call("page", str(page)))
    if not batch:
        break
    items.extend(batch)
    page += 1
print(page - 1, "pages", items)
