class C:
    f = abs
    g = len
    h = str.upper
print(C.f(-3), C().f(-3), C.g([1]), C().g("ab"), C.h("x"))
