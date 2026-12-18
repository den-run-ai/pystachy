# error: typing.Any is only supported in the parameter and return annotations of a function
# An Iterable[Any] field is no stored interface, whose items have one type (#1404).
from typing import Any, Iterable


class Loose:
    span: Iterable[Any]

    def __init__(self, span: Iterable[Any]) -> None:
        self.span = span


a = Loose([1, "x"])
print(list(a.span))
