# The binding may be a type that may be None, or a union: the recursive call's value is one
from typing import Generic, TypeVar

T = TypeVar("T")


class Query(Generic[T]):
    def walk(self, n: int) -> T:
        if n > 0:
            inner = self.walk(n - 1)
            return self.merge(inner, n)
        return self.empty()

    def empty(self) -> T:
        raise NotImplementedError

    def merge(self, a: T, n: int) -> T:
        return a


class Text(Query[str | None]):
    def empty(self) -> str | None:
        return None

    def merge(self, a: str | None, n: int) -> str | None:
        return str(n) if a is None else a + str(n)


class Mixed(Query[int | str]):
    def empty(self) -> int | str:
        return 0

    def merge(self, a: int | str, n: int) -> int | str:
        if isinstance(a, int):
            return a + n if n < 3 else str(a) + "!"
        return a + str(n)


print(Text().walk(0), Text().walk(3), Mixed().walk(2), Mixed().walk(4))
