# error: keyword arguments to str.split() are not supported; pass them by position
# (named out of the parameters' order, which CPython evaluates maxsplit first in)
print("a,b".split(maxsplit=1, sep=","))
