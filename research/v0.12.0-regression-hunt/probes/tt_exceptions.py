import tomllib

def div(a: int, b: int) -> float:
    try:
        return a / b
    except ZeroDivisionError:
        return float("inf")
    finally:
        pass
def parse(s: str) -> int:
    try:
        return int(s)
    except ValueError as e:
        return -1
print(div(1, 2), div(1, 0), parse("12"), parse("x"))
try:
    tomllib.loads("bad =")
except ValueError as e:
    print(type(e).__name__)
