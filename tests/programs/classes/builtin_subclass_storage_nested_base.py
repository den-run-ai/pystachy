# A class whose builtin base holds containers of a builtin type whose items hold the family of
# that type's subclasses (#1804): typing its base must not ask for its own base again.
class S(list[int]):
    pass


class Table(dict[str, list[int]]):
    pass


class Rows(list[list[int]]):
    pass


def keep(a: list[list[int]]) -> None:
    a.append(S())


held: list[list[int]] = [[1]]
keep(held)
t = Table()
t["a"] = [1, 2]
r = Rows()
r.append([3])
print(t, len(r), r[0], len(held), type(held[1]).__name__)
