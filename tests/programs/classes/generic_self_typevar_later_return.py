# A recursive call made before the first return takes the method to return what the receiver's
# class binds T to; a later return of another type joins it, so each call's value keeps its type
from typing import Generic, TypeVar

T = TypeVar("T")


class Steps(Generic[T]):
    def walk(self, n: int) -> T:
        if n:
            inner = self.walk(n - 1)
            print(inner, type(inner).__name__)
            return 2.0
        return 1


class FloatSteps(Steps[float]):
    pass


class Probe(Generic[T]):
    def walk(self, n: int) -> T:
        if n:
            inner = self.walk(n - 1)
            if isinstance(inner, str):
                return "string"
            return 42
        return 42


class StrProbe(Probe[str]):
    pass


result = FloatSteps().walk(2)
print(result, type(result).__name__)
print(StrProbe().walk(2), StrProbe().walk(0))
