# error: cannot infer the type of field 'v' here, before the program assigns it; annotate it (self.v: T = ...)
# A copy of an object made before the store that types one of its fields (a call of an
# unannotated function) compiles: the copy reads each field by its type, which nothing has
# decided yet, as a read of the field does; CPython prints 3 1.5 3 False (#118)
import copy


def pick(k):
    return k


class P:
    def __init__(self) -> None:
        self.n = 3
        self.c: P = copy.copy(self)
        self.v = pick(k=1.5)


p = P()
print(p.n, p.v, p.c.n, hasattr(p.c, "v"))
