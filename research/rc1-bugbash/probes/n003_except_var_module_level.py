err = 1
try:
    raise KeyError("k")
except KeyError as err:
    pass
try:
    print(err)
except NameError:
    print("NameError")
