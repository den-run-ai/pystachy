# error: items_join_returned.py:5: error: expected int, got float: 'xs' holds int items; annotate it with their union (xs: list[int | float] = ...) (compiling readings() for the call at
# (a container that the function returns: its callers take its type, outside the union attempt)
def readings():
    xs = [1, 2]
    xs.append(2.5)
    return xs


print(readings())
