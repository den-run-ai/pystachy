# error: keyword arguments to str.split() are not supported; pass them by position
# (sep by position and by name: CPython raises TypeError)
print("a,b".split(",", sep=","))
