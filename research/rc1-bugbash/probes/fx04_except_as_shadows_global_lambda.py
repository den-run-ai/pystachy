x = 10
try:
    raise KeyError("k")
except KeyError as x:
    f = lambda: repr(x)
    print(f())
try:
    print(x)
except NameError:
    print("NameError")
