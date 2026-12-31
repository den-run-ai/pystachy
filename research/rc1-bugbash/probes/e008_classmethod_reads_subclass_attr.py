class A:
    factor = 2
    @classmethod
    def scale(cls, x: int) -> int:
        return x * cls.factor

class B(A):
    factor = 10

class C(B):
    pass

print(A.scale(3), B.scale(3), C.scale(3), C().scale(1))
