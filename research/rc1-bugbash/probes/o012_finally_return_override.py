def f() -> str:
    try:
        return "try"
    finally:
        print("finally runs")

def g() -> int:
    for i in range(3):
        try:
            if i == 1:
                continue
            print("body", i)
        finally:
            print("fin", i)
    return 0

print(f(), g())
