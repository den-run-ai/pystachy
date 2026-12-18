from typing import Generic, TypeVar

from cyb_p import Pair, Type

T = TypeVar("T")
S = TypeVar("S")


class Visitor(Generic[T]):
    def visit(self, t: Type) -> T:
        raise NotImplementedError


class Two(Generic[T, S]):
    def first(self, t: T) -> T:
        return t

    def second(self, s: S) -> S:
        return s


class Translator(Visitor[Type]):
    def visit(self, t: Type) -> Type:
        return t


class Both(Visitor[Pair]):
    def visit(self, t: Type) -> Pair:
        return Pair(t, Type("unit"))


class Same(Two[Type, Type]):
    def swap(self, t: Type) -> Type:
        return self.second(self.first(t))
