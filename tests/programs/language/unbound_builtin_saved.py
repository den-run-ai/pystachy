# A saved name keeps its value across a later assignment to the global.
import sys


def replacement(s: str) -> int:
    return -1


def local(s: str) -> int:
    saved = len
    return saved(s)


if sys.argv[0] == "":
    len = replacement

g = len
print(g("abc"), local("abcd"))
len = replacement
print(g("abcdef"), local("abcde"))
