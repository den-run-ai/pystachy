# error: cannot infer what gather() returns: recursion already used int, and it returns list; annotate its return type
# A method that returns its generic class's own type variable and calls itself before a return
# statement, whose first return gives an empty list where the receiver's class binds an int
from typing import Generic, TypeVar

T = TypeVar("T")


class Gather(Generic[T]):
    def gather(self, depth: int) -> T:
        if depth > 0:
            rest = self.gather(depth - 1)
            print(rest)
            return []
        return self.zero()

    def zero(self) -> T:
        raise NotImplementedError


class Ints(Gather[int]):
    def zero(self) -> int:
        return 0


print(Ints().gather(1))
