# error: unpacking a list[int] into the arguments of a function is not supported (a tuple's items are)
# a run-time pack into a classmethod or a staticmethod is not supported
class Base:
    @classmethod
    def cm(cls, a: int, b: int = 1) -> str:
        return f"{cls.__name__}.cm({a}, {b})"

    @staticmethod
    def sm(a: int, b: int = 1) -> str:
        return f"sm({a}, {b})"


class Sub(Base):
    @classmethod
    def cm(cls, a: int, b: int = 2, c: int = 3) -> str:
        return f"{cls.__name__}.cm({a}, {b}, {c})"


def go(xs: list[int]) -> None:
    print(Base.cm(*xs), Sub.cm(*xs), Base.sm(*xs))
    o: Base = Sub()
    print(o.sm(*xs))


go([1])
go([1, 2])
