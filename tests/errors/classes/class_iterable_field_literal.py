# error: unsupported type annotation
# An Iterable field whose item type is a Literal keeps the earlier rule (#1404)
from typing import Iterable, Literal


class Modes:
    names: Iterable[Literal["r", "w"]]

    def __init__(self, names: Iterable[Literal["r", "w"]]) -> None:
        self.names = names


print(list(Modes(["r"]).names))
