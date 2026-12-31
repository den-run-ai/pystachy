def f() -> str:
    v = "a"
    del v
    try:
        return v
    except UnboundLocalError:
        return "deleted"

print(f())
