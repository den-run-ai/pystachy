# A class body's field names another module's Iterable alias as that module's attribute
# (#1404). No other class of the program declares such a field.
import iterable_field_support.aliases
from iterable_field_support import aliases as al


class Bag:
    xs: al.Ints

    def __init__(self, xs: iterable_field_support.aliases.Ints) -> None:
        self.xs = xs


class Words:
    def __init__(self, ws: al.Strs) -> None:
        self.ws = list(ws)


print(sum(Bag([1, 2]).xs), sum(Bag((3, 4)).xs), len(list(Bag({5: "a"}).xs)))
print(Words(("b", "a")).ws, Words("cd").ws)
