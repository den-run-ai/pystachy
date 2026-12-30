# A function compiled for an int argument (#711) that calls itself before a return statement
# returns what its annotation says there, a float: the int beside it in the conditional
# expression joins it as int | float, so the int stays an int, as in CPython
def last(x: float, n: int) -> float:
    return x if n == 0 else last(x, n - 1)


print(last(3, 2), last(3, 0), last(1.5, 1), last(3, 2) / 2)
