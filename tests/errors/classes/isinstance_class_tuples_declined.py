# error: 'Base' object has no method 'label'
# isinstance(x, (A, B)) narrows x to the union A | B only where its function does not compile
# without it. Here it compiles with it neither (a union is no Base argument), so the narrowing
# is declined and the error without it is reported.
class Base:
    def __init__(self, n: int) -> None:
        self.n = n


class A(Base):
    def label(self) -> str:
        return "a" + str(self.n)


class B(Base):
    def label(self) -> str:
        return "b" + str(self.n)


def size(x: Base) -> str:
    return str(x.n)


def name_of(x: Base) -> str:
    if isinstance(x, (A, B)):
        return x.label() + size(x)
    return "-"


print(name_of(A(1)))
