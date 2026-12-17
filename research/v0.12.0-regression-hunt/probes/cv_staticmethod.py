class C:
    @staticmethod
    def s(x: int) -> int:
        return x + 1
    @classmethod
    def c(cls, x: int) -> str:
        return cls.__name__ + str(x)
class D(C):
    pass
print(C.s(1), C().s(2), D.c(3), D().c(4), C.c(5))
f = C().s
g = D.c
print(f(9), g(9))
