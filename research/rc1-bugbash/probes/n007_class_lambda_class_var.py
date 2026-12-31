class C:
    k = 5
    get = staticmethod(lambda: 1)

print(C.get())
