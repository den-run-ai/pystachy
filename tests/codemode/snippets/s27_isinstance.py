import json
from codemode import call

user = json.loads(call("get_user", "ana"))
for key, value in user.items():
    if isinstance(value, str):
        kind = "text"
    elif isinstance(value, (int, float)):
        kind = "number"
    elif value is None:
        kind = "missing"
    else:
        kind = "other"
    print(key, kind)
