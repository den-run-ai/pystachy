def make():
    class P:
        pass
    return P()

a = make()
b = make()
print(type(a) is type(b), isinstance(a, type(b)), type(a).__name__)
