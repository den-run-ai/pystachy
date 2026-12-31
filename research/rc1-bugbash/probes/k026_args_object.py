def show(*args: object) -> str:
    return "|".join(repr(a) for a in args)

items = [1, "two", 3.0]
print(show(*items))
print(show(*items, None))
