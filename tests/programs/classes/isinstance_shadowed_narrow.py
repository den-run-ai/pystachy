# A test isinstance(b, A) where a parameter A shadows class A and holds another class: b keeps its
# own type, which the test does not narrow to class A's (whose fields an object of C lacks)
class Base:
    def __init__(self) -> None:
        self.x = 1


class A(Base):
    def __init__(self) -> None:
        super().__init__()
        self.a = "a"


class C(Base):
    def __init__(self) -> None:
        super().__init__()
        self.c = 3.5


def f(b: Base, A: type[C]) -> None:
    if isinstance(b, A):
        print("matched", b.x)
        try:
            print(getattr(b, "a"))
        except AttributeError:
            print("no field a")
    else:
        print("no match", b.x)


f(C(), C)
f(Base(), C)
