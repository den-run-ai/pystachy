from typing import Generic, TypeVar

T = TypeVar("T")


class Visitor(Generic[T]):
    def visit_int(self, n: int) -> T:
        raise NotImplementedError

    def visit_str(self, s: str) -> T:
        raise NotImplementedError


class Translator(Visitor[str]):
    def visit_int(self, n: int) -> str:
        return "int:" + str(n)

    def visit_str(self, s: str) -> str:
        return "str:" + s


import cyb_n  # noqa: E402


class Last(cyb_n.Expand):
    def visit_str(self, s: str) -> str:
        return "last+" + super().visit_str(s)
