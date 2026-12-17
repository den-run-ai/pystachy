# A method that returns one of its generic class's own type variables and calls itself before a
# return statement (#962), where a generic class in between passes the variables on in another
# order (class Swap(Generic[V, K], Pair[K, V])): each is bound by its position in the class that
# declares the method, through every generic base, so first() returns a str and second() a float
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class Pair(Generic[K, V]):
    def first(self, n: int) -> K:
        if n > 0:
            x = self.first(n - 1)
            print("first", x)
        return self.key()

    def second(self, n: int) -> V:
        if n > 0:
            x = self.second(n - 1)
            print("second", x)
        return self.value()

    def key(self) -> K:
        raise NotImplementedError

    def value(self) -> V:
        raise NotImplementedError


class Swap(Generic[V, K], Pair[K, V]):
    pass


class Named(Swap[float, str]):
    def key(self) -> str:
        return "k"

    def value(self) -> float:
        return 2.5


n = Named()
print(n.first(1), n.second(1))
