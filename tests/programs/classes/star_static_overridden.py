# a pack of static length (a tuple display or variable of known shape) into a method that a
# subclass overrides with another default count: an ordinary call, dispatched to the object's class
class Base:
    def m(self, a: int, b: int = 1) -> str:
        return f"Base.m({a}, {b})"


class Sub(Base):
    def m(self, a: int, b: int = 2, c: int = 3) -> str:
        return f"Sub.m({a}, {b}, {c})"


def call(o: Base) -> None:
    pair = (10, 20)
    print(o.m(*pair))
    print(o.m(*(5,)))


call(Base())
call(Sub())
