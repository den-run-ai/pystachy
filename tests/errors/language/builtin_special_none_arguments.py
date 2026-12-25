# error: 'int' has no method '__repr__'
# (of an int | None, with an argument: CPython's TypeError, for None too)
def show(x: int | None) -> str:
    return x.__repr__(1)


print(show(None))
