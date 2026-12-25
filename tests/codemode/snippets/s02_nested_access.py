import json
from codemode import call

w = json.loads(call("weather", "Paris"))
cur = w["current"]
print(f"{w['city']}: {cur['temp_c']}C, {cur['condition']}, wind {cur['wind_kph']} kph")
