# error: parameter 'x' of A.__init__() needs a type annotation: it is passed int here and str at
# (a subclass's super().__init__() passes the base's __init__ an int, a construction a str)
class A(Exception):
    def __init__(self, x):
        super().__init__(x)
        self.x = x


class B(A):
    def __init__(self) -> None:
        super().__init__(3)


print(A("s").x, B().x)
