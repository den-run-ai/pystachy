# A generic visitor's helpers that return the class's own type variable (#962, as mypy's
# TypeQuery.query_types does): def query_types(self, types) -> T calls accept() on each type,
# whose visit methods call query_types() again before it returns. The receiver's class binds T
# (class Collect(TypeQuery[list[int]])), also through generic classes in between that pass
# their type variable on, so the recursive call knows what it returns
from __future__ import annotations

from abc import abstractmethod
from typing import Generic, Iterable, TypeVar

T = TypeVar("T")


class Type:
    def __init__(self, line: int) -> None:
        self.line = line

    def accept(self, visitor: TypeVisitor[T]) -> T:
        raise RuntimeError("Not implemented", type(self))


class AnyType(Type):
    def accept(self, visitor: TypeVisitor[T]) -> T:
        return visitor.visit_any(self)


class VarType(Type):
    def __init__(self, line: int, bound: Type, default: Type, values: list[Type]) -> None:
        super().__init__(line)
        self.bound = bound
        self.default = default
        self.values = values

    def accept(self, visitor: TypeVisitor[T]) -> T:
        return visitor.visit_var(self)


class SpecType(Type):
    def __init__(self, line: int, bound: Type, default: Type, prefix: Type) -> None:
        super().__init__(line)
        self.bound = bound
        self.default = default
        self.prefix = prefix

    def accept(self, visitor: TypeVisitor[T]) -> T:
        return visitor.visit_spec(self)


class TypeVisitor(Generic[T]):
    @abstractmethod
    def visit_any(self, t: AnyType, /) -> T:
        pass

    @abstractmethod
    def visit_var(self, t: VarType, /) -> T:
        pass

    @abstractmethod
    def visit_spec(self, t: SpecType, /) -> T:
        pass


class SyntheticTypeVisitor(TypeVisitor[T]):
    pass


class TypeQuery(SyntheticTypeVisitor[T]):
    def __init__(self) -> None:
        self.seen: set[Type] | None = None
        self.skip = False

    @abstractmethod
    def strategy(self, items: list[T]) -> T:
        raise NotImplementedError

    def visit_any(self, t: AnyType, /) -> T:
        return self.strategy([])

    def visit_var(self, t: VarType, /) -> T:
        return self.query_types([t.bound, t.default] + t.values)

    def visit_spec(self, t: SpecType, /) -> T:
        return self.query_types([t.bound, t.default, t.prefix])

    def query_types(self, types: Iterable[Type]) -> T:
        return self.strategy([t.accept(self) for t in types])


class Collect(TypeQuery[list[int]]):
    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def strategy(self, items: list[list[int]]) -> list[int]:
        out = []
        for item in items:
            out.extend(item)
        return out

    def visit_any(self, t: AnyType, /) -> list[int]:
        self.count += 1
        return [t.line]


class Mid(TypeQuery[T]):
    def visit_any(self, t: AnyType, /) -> T:
        return self.strategy([])


class AnyQuery(Mid[bool]):
    def __init__(self, line: int) -> None:
        super().__init__()
        self.line = line
        self.hit = False

    def strategy(self, items: list[bool]) -> bool:
        return self.hit or any(items)

    def visit_var(self, t: VarType, /) -> bool:
        self.hit = self.hit or t.line == self.line
        return super().visit_var(t)


class Lines(Mid[set[int]]):
    def strategy(self, items: list[set[int]]) -> set[int]:
        out: set[int] = set()
        for item in items:
            out |= item
        return out

    def visit_any(self, t: AnyType, /) -> set[int]:
        return {t.line}


a = AnyType(1)
v = VarType(2, a, AnyType(3), [AnyType(4)])
s = SpecType(5, v, a, AnyType(6))
c = Collect()
print(s.accept(c), c.count)
print(s.accept(AnyQuery(2)), s.accept(AnyQuery(9)), sorted(s.accept(Lines())))
