class A:
    def who(self) -> str:
        return "A"
class B(A):
    def who(self) -> str:
        return "B" + super().who()
class C(A):
    def who(self) -> str:
        return "C" + super().who()
class D(B, C):
    def who(self) -> str:
        return "D" + super().who()

print(D().who(), [k.__name__ for k in D.__mro__])
