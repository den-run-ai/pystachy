def f():
    try:
        raise KeyError("a")
    except KeyError as e:
        raise ValueError("b") from e

try:
    f()
except ValueError as e:
    print(e, type(e.__cause__).__name__, e.__cause__)
