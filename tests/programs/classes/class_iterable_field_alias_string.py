# A class whose only Iterable field is annotated with an alias declared as a string
# (Names: TypeAlias = "Iterable[str]"), in a program that names Iterable in no other
# annotation: the field is a stored interface (#1404), as one with an assigned alias is
from typing import Iterable, TypeAlias

Names: TypeAlias = "Iterable[str]"


class Report:
    names: Names

    def __init__(self, names: Names) -> None:
        self.names = names

    def shout(self) -> list[str]:
        return [x.upper() for x in self.names]


print(Report(["a", "b"]).shout())
print(Report(("c",)).shout())
r = Report(["d"])
r.names = {"e": 1}
print(r.shout())
