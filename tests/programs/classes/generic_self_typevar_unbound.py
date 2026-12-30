# A method that returns its generic class's own type variable and calls itself before a return
# statement, on an object of the generic class itself, whose class binds the variable to nothing:
# its return that does not depend on the recursion, self.mark(depth), gives what it returns (an
# object of Steps, which derives from Walk[int], returns an int there)
from typing import Generic, TypeVar

T = TypeVar("T")


class Walk(Generic[T]):
    def mark(self, depth):
        return depth

    def walk(self, depth: int) -> T:
        if depth > 0:
            inner = self.walk(depth - 1)
            print(inner)
        return self.mark(depth)


class Steps(Walk[int]):
    pass


print(Steps().walk(1))
print(Walk().walk(2))
