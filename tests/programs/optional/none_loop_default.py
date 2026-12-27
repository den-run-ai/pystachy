# A str | None item given a default inside a loop and then read as a str. A loop's back edge
# must not cost the typed-IR check what it knows of the default: a string constant is not None.
def for_target(ps: list[str | None]) -> None:
    for x in ps:
        if x is None:
            x = "a"
        print(x + "+")


def enumerated(ps: list[str | None]) -> None:
    for i, x in enumerate(ps):
        if x is None:
            x = "a"
        print(i, x.upper())


def items(ps: dict[str, str | None]) -> None:
    for k, x in ps.items():
        if x is None:
            x = "a"
        print(k + x)


def while_index(ps: list[str | None]) -> None:
    i = 0
    while i < len(ps):
        x = ps[i]
        if x is None:
            x = "a"
        print(x + "+")
        i += 1


def or_default(ps: list[str | None]) -> None:
    for x in ps:
        x = x or "a"
        print(x + "+")


def conditional(ps: list[str | None]) -> None:
    for x in ps:
        y = x if x is not None else "a"
        x = y
        print([c for c in x], len(x))


def copied(ps: list[str | None]) -> None:
    for p in ps:
        x = p
        if x is None:
            x = "a"
        print((x, len(x)))


def nested(ps: list[str | None]) -> None:
    for r in range(2):
        for x in ps:
            if x is None:
                x = "a"
            print(r, x.upper())


for_target(["b", None])
enumerated(["b", None, "c"])
items({"k": "b", "j": None})
while_index([None, "b"])
or_default(["b", None, ""])
conditional([None, "bc"])
copied(["b", None])
nested([None, "b"])
