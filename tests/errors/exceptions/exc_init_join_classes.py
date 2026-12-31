# error: parameter 'o' of E.__init__() needs a type annotation: it is passed C here and B at
# (two classes deriving from A: the annotation says whether the parameter holds an A)
class A:
    pass


class B(A):
    pass


class C(A):
    pass


class E(Exception):
    def __init__(self, o):
        self.o = o


print(type(E(B()).o).__name__, type(E(C()).o).__name__)
