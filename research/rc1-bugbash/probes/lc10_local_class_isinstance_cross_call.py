def make():
    class T:
        pass
    return T

A = make()
B = make()
a = A()
print(isinstance(a, A), isinstance(a, B), A is B)
