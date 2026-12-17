# pystachy: dynamic-any
from typing import Any

def risky(v: Any) -> Any:
    return v["k"]
for v in [{"k": 1}, {}, [1], None]:
    try:
        print(risky(v))
    except KeyError as e:
        print("KeyError", e)
    except TypeError as e:
        print("TypeError", type(e).__name__)
try:
    x: Any = 1
    x.nope
except AttributeError as e:
    print("AttributeError", e)
