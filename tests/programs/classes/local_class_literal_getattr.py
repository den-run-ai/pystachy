# A class inside a function that runs once, in a program that reads attributes by string literals
# (getattr(o, "x"), hasattr(o, "y"), setattr(o, "x", v)): no function is reached by a name the
# program computes, so the class statement runs once, as CPython runs it.
def main() -> None:
    class Point:
        def __init__(self, x: int) -> None:
            self.x = x

        def norm(self) -> int:
            return abs(self.x)

    p = Point(-3)
    setattr(p, "x", -4)
    print(getattr(p, "x"), hasattr(p, "y"), hasattr(p, "norm"), getattr(p, "norm")())
    print(type(p).__name__, type(p).__qualname__)


main()
