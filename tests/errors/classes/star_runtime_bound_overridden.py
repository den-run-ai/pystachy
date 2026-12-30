# error: unpacking a list[int] into the arguments of a function is not supported: a class deriving from Base defines its own m(), whose parameters may differ; pass the arguments one by one
# a bound method taken from a Base value, which may be a Sub's, whose m() takes other parameters
from typing import Callable


class Base:
    def m(self, a: int) -> str:
        return f"Base.m({a})"


class Sub(Base):
    def m(self, a: int, b: int = 0) -> str:
        return f"Sub.m({a}, {b})"


def run(xs: list[int]) -> None:
    b: Base = Sub()
    f = b.m
    print(f(*xs))


run([1])
run([1, 2])
