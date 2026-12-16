# A replacement can take calls that the corresponding builtin does not.
import sys


def mylen(x: str) -> int:
    return 11


if sys.argv[0] != "":
    len = mylen
print(len(x="abc"))
saved = len
print(saved(x="a"))
