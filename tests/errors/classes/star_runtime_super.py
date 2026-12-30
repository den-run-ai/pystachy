# error: unpacking a list[int] into the arguments of a function is not supported (a tuple's items are)
# a run-time pack into super().m() is not supported (Sub.m's own pack would be)
class Base:
    def m(self, a: int, b: int = 1) -> str:
        return f"Base.m({a}, {b})"


class Sub(Base):
    def m(self, a: int, b: int = 2, c: int = 3) -> str:
        return "Sub/" + self.up([a, b])

    def up(self, xs: list[int]) -> str:
        return super().m(*xs)


print(Sub().m(4))
print(Sub().up([7]))
