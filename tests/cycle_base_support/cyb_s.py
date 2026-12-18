from typing import Generic, TypeVar

import cyb_r

T = TypeVar("T")


class Visitor(Generic[T]):
    def visit(self, t: "cyb_r.Type") -> T:
        raise NotImplementedError


class Translator(Visitor[cyb_r.Type]):
    def visit(self, t: "cyb_r.Type") -> "cyb_r.Type":
        return cyb_r.Type("translated+" + t.name)
