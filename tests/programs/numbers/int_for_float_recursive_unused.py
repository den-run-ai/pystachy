# A function given an int for its float parameter returns that int, also where it calls itself
# and drops the result, where its first return forwards the recursive call's, and where a later
# return gives a float


def dropped(x: float, n: int) -> float:
    if n > 0:
        dropped(x, n - 1)
    return x


def forwarded(x: float, n: int) -> float:
    if n > 100:
        return forwarded(x, n - 1)
    return x


def joined(x: float, n: int) -> float:
    if n > 0:
        joined(x, n - 1)
    if n == 5:
        return x
    return x * 0.5


print(dropped(6, 2), type(dropped(6, 2)).__name__, dropped(1.5, 1))
print(forwarded(4, 2), type(forwarded(4, 2)).__name__)
print(joined(3, 1), joined(3, 5), type(joined(3, 5)).__name__)
