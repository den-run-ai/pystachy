# error: keyword arguments to str.strip() are not supported; pass them by position
# (CPython's str.strip() takes no keyword arguments)
print("a,b".strip(chars=","))
