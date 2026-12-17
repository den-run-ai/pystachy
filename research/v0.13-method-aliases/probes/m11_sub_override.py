class A:
    def f(self) -> str:
        return "A.f"

    g = f


class B(A):
    def f(self) -> str:
        return "B.f"


print(B().f(), B().g(), A().g())
