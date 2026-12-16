# A view has list storage but CPython still hashes the queried value. None of
# these bindings proves the value is a list throughout the function or module.
d = {1: "a", 2: "b"}
inner: object = [1]
xs = [1]
xs = d.keys()
try:
    print(inner in xs)
except TypeError:
    print("keys")

ys: list[int] = [1, 2]
if len(d) > 1:
    ys = d.keys()
try:
    print(inner in ys)
except TypeError:
    print("conditional")


def check(choices: list[int]) -> None:
    try:
        print(inner in choices)
    except TypeError:
        print("parameter")
    choices = [1]

    items = [1, 2]
    if len(d) > 0:
        items = d.keys()
    try:
        print(inner in items)
    except TypeError:
        print("local")


check(xs)
