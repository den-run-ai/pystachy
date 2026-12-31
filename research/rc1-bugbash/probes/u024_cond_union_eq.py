def g(flag):
    return 1 if flag else "1"

a = g(True)
b = g(False)
print(a == 1, b == "1", a == b, str(a) == b)
