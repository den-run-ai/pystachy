# f(*xs) of a list (or another pack whose length only the run time knows) into an *args of Any
# items, *args: object: the items past the positional parameters become object values, a new
# runtime-length tuple of them, with arguments around the pack in their order; a mutable item
# stays the same object
def show(*xs: object) -> str:
    return " ".join(str(x) for x in xs) + f" ({len(xs)})"


def first(a: object, *rest: object) -> str:
    return f"{a} + {rest}"


def typed(a: int, *rest: object) -> str:
    return f"{a + 1} {rest}"


def keep(*xs: object) -> tuple[object, ...]:
    return xs


names = ["a", "b"]
nums = [1, 2, 3]
none: list[int] = []
print(show(*names), show(*nums), show(*none))
print(show(*enumerate(names)), show(*zip(names, nums)))
print(show("x", *nums, "y"))
print(first(*nums), first(*names))
print(typed(*nums), typed(5, *names))
mixed: list[int | str] = [1, "two"]
print(show(*mixed))
pairs = [[1], [2]]
print(show(*pairs), show(*{"k": 1}), show(*"hi"))
kept = keep(*pairs)
pairs[0].append(9)
print(kept, len(kept))
