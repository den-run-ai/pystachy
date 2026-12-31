def f() -> None:
    try:
        raise ValueError("inner")
    except ValueError:
        print("logging")
        raise

try:
    f()
except ValueError as e:
    print("outer", e)
