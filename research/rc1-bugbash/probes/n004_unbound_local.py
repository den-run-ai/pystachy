x = 10
def f() -> int:
    try:
        return x
    finally:
        pass
    x = 5
    return x

try:
    print(f())
except UnboundLocalError as e:
    print("UnboundLocalError", e)
