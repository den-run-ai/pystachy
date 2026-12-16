# An untaken handler leaves the builtin visible at module level and in functions.
def mylen(s: str) -> int:
    return -1


def f() -> int:
    return 1


def size(s: str) -> int:
    return len(s)


try:
    n = f()
except ValueError:
    len = mylen
print(len("abc"), n)
print(size("abcd"))
