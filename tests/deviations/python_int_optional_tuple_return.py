# pystachy: python-int
# Existing checked 64-bit storage boundary (docs/python-int.md#storage-boundaries): a function
# that returns a tuple holding an int, and None, returns a 64-bit tuple or None. Its returns of
# a large int raise OverflowError, whichever return comes first; they returned a truncated int
# when the tuple came first. CPython returns these large ints.


def pair(x: int, flag: bool):
    if flag:
        return (x * x, "big")
    return None


def pair_late(x: int, flag: bool):
    if not flag:
        return None
    return (x * x, "big")


def nested(x: int, flag: bool):
    if flag:
        return ((x * x, 1), "n")
    return None


print(pair(3, True), pair(3, False), pair_late(3, True), pair_late(3, False))
print(nested(-3, True), nested(3, False))
print(pair(-2 ** 31, True), nested(3037000499, True))
try:
    print(pair(10 ** 10, True))
except OverflowError as e:
    print("pair:", e)
try:
    print(pair_late(10 ** 10, True))
except OverflowError as e:
    print("pair_late:", e)
try:
    print(nested(-10 ** 10, True))
except OverflowError as e:
    print("nested:", e)
