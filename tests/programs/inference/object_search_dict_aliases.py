# A view has list storage but CPython still hashes the queried value. None of
# these bindings proves the value is a list throughout the function or module.
d: dict[str, int] = {"a": 1, "b": 2}
inner: object = ["a"]
xs: list[str] = ["a"]
xs = d.keys()
try:
    print(inner in xs)
except TypeError:
    print("keys")

ys: list[str] = ["a", "b"]
if len(d) > 1:
    ys = d.keys()
try:
    print(inner in ys)
except TypeError:
    print("conditional")


def check(choices: list[str]) -> None:
    try:
        print(inner in choices)
    except TypeError:
        print("parameter")
    choices = ["a"]

    items: list[str] = ["a", "b"]
    if len(d) > 0:
        items = d.keys()
    try:
        print(inner in items)
    except TypeError:
        print("local")


check(xs)
