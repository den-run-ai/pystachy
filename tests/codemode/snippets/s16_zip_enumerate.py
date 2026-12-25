import json
from codemode import call

w = json.loads(call("weather", "Paris"))
days = [d["day"] for d in w["forecast"]]
his = [d["hi"] for d in w["forecast"]]
for n, (day, hi) in enumerate(zip(days, his), start=1):
    print(n, day, hi)
