# A dict display of json.loads() values, written with json.dumps(indent=): what a code mode
# snippet makes of a tool's JSON answer (tests/codemode/snippets/s15_dumps_indent.py, which
# the acceptance benchmark runs). The compiler's check of its own IR accepts the display's
# stores (#2261: it read the recursive type's name and the type's own union as two types, and
# warned in every such program).
import json

w = json.loads('{"city": "Paris", "forecast": [{"day": "Mon", "hi": 9}, {"day": "Tue", "hi": 11}]}')
summary = {"city": w["city"], "max": max(d["hi"] for d in w["forecast"]), "first": w["forecast"][0]}
print(json.dumps(summary, indent=2))

days = {"days": w["forecast"], "city": w["city"], "none": None}
print(json.dumps(days, indent=1, sort_keys=True))
