# Dict displays that hold json.loads() values beside ints, floats, strs, bools and None, which
# become JSONValue values too (tests/programs/library/json_value_dicts.py, #2261). They live
# here because a module that opts in to dynamic Any does not yet take such a display.
import json


def summary(text: str) -> str:
    data = json.loads(text)
    return json.dumps({"city": data["city"], "days": 2})


def mixed(text: str) -> str:
    data = json.loads(text)
    held = {"k": data["city"], "n": None, "b": True, "f": 1.5, "s": "x", "l": [1, "a"], "d": {"q": 1}}
    held["more"] = 3
    return json.dumps(held)
