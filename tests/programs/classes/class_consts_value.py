# A class-body default reads an earlier annotated class attribute that is no constant: the list
# it bound, as CPython reads the class namespace (once rejected).
class C:
    xs: list[int] = [1]
    ys: list[int] = xs + [2]


print(C.ys)
