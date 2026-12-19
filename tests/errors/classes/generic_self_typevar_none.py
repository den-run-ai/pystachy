# error: cannot infer what walk() returns: recursion already used None
# A method that returns its class's type variable and calls itself before its first return
# takes that call to return what the receiver's class binds: None here, which a return of an
# int does not change (a class that binds another type is compiled again with what it returns)
from typing import Generic, TypeVar

T = TypeVar("T")


class Q(Generic[T]):
    def walk(self, n: int) -> T:
        if n:
            self.walk(n - 1)
        return 7


class X(Q[None]):
    pass


print(X().walk(2))
