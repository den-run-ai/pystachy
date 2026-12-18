# A method of a generic class that returns the class's own type variable and calls itself before
# a return statement (#962), in a class that binds the variable to one type and returns another,
# which CPython does not check: the recursive call is taken to return the binding, and the
# function is compiled again returning what its return statement gives, as CPython does
from typing import Generic, TypeVar

T = TypeVar("T")


class Walk(Generic[T]):
    def mark(self, depth: int) -> T:
        raise NotImplementedError

    def walk(self, depth: int) -> T:
        if depth > 0:
            inner = self.walk(depth - 1)
            print(depth, inner, type(inner).__name__)
        return self.mark(depth)


class Names(Walk[int]):
    def mark(self, depth):
        return "d" + str(depth)


class Halves(Walk[float]):
    def mark(self, depth):
        return depth


n = Names().walk(2)
h = Halves().walk(2)
print(n, type(n).__name__, h, type(h).__name__)
