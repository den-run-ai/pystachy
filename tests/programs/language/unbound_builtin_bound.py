# A replacement can take calls that the corresponding builtin does not.
import sys


def mylen(x: str) -> int:
    return 11


def negative(n: int) -> bool:
    return n < 0


if sys.argv[0] != "":
    len = mylen
    abs = negative
print(len(x="abc"))
saved = len
print(saved(x="a"))
# The builtin returns an integer. The replacement must still return a bool.
check = abs
print(check(-3))
