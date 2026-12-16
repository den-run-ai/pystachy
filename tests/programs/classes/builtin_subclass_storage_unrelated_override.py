# A list subclass that overrides __getitem__ and is never stored, beside one stored as a
# list[list[int]]'s item: indexing a plain list of lists keeps the builtin list's indexing.
class Stack(list[int]):
    pass


class Odd(list[int]):
    def __getitem__(self, i: int) -> str:
        return "odd"


def keep(a: list[list[int]]) -> None:
    a.append(Stack())


sink: list[list[int]] = []
keep(sink)
plain = [[1, 2]]
print(plain[0][0] + 1, len(sink), Odd([5])[0])
