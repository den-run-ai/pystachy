import json
from codemode import call

users = [json.loads(call("get_user", u)) for u in ["ana", "bo", "cy"]]
top = max(users, key=lambda u: u["followers"])
no_email = [u["login"] for u in users if u["email"] is None]
print(top["name"], no_email)
