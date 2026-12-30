# __slots__, a tuple of string literals, is alike in every run of a class statement inside a
# function that runs more than once
def f(n: int) -> list[int]:
    class P:
        __slots__ = ("v",)

        def __init__(self, v: int) -> None:
            self.v = v

    return [P(i).v for i in range(n)]


print(f(2), f(3))
