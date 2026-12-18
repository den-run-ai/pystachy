# A first return that only forwards the recursive call's result takes the binding of the
# receiver's class, each subclass its own
from typing import Generic, TypeVar

T = TypeVar("T")


class Query(Generic[T]):
    def base(self) -> T:
        raise NotImplementedError

    def descend(self, n: int) -> T:
        if n:
            return self.descend(n - 1)
        return self.base()


class Names(Query[str]):
    def base(self) -> str:
        return "s"


class Counts(Query[int]):
    def base(self) -> int:
        return 7


print(Names().descend(3) + "!", Counts().descend(3) + 1)
