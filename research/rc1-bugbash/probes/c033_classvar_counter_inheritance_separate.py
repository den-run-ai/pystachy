class A:
    n = 0
    @classmethod
    def bump(cls) -> int:
        cls.n += 1
        return cls.n

class B(A):
    pass

print(A.bump(), B.bump(), B.bump(), A.n, B.n)
