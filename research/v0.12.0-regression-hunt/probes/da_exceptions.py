# pystachy: dynamic-any
from typing import Any

def risky(x: Any) -> Any:
    try:
        return 10 / x
    except ZeroDivisionError:
        return "div0"
    except TypeError:
        return "type"


print(risky(2), risky(0), risky("s"), risky(0.5))
d: Any = {}
try:
    d["missing"]
except KeyError as e:
    print("KeyError", e)
l: Any = []
try:
    l[3]
except IndexError as e:
    print("IndexError", e)
