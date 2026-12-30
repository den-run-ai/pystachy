# None and then an empty list that the append after it types: x is a list[int] | None.
def f(c: bool) -> None:
    x = None
    if c:
        x = []
    if x is not None:
        x.append(1)
    print(x)


f(True)
