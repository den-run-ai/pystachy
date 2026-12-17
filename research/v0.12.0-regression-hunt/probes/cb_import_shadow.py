import math
def f() -> str:
    try:
        import json
        raise ValueError("x")
    except ValueError:
        pass
    return "ok"
print(f(), math.floor(2.5))
def g(x: int) -> int:
    try:
        return int(str(x))
    except Exception:
        return -1
print(g(5))
