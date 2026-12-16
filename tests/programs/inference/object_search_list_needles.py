# An object need not have the type of any list item, or even a hash.
class Plain:
    pass


class Match:
    def __eq__(self, other: object) -> bool:
        return other == 2

    def __hash__(self) -> int:
        return 12345


values = [1, 2, 3, 2]
plain: object = Plain()
inner: object = [1, 2]
needle: object = Match()
print(plain in values, inner in values, plain not in values)
print(needle in values, values.count(needle), values.index(needle))
values.remove(needle)
print(values)
pairs = [(0, 1), (1, 2)]
held: object = (needle, 1)
print(inner in pairs, held in pairs)
deep: object = 0
for _ in range(40):
    deep = (deep, deep)
print(deep in values)
try:
    values.remove(inner)
except ValueError as error:
    print(error)
try:
    values.index(inner)
except ValueError as error:
    print(error)


def local_check() -> None:
    typed: list[int] = [1, 2]
    print(needle in typed, inner not in typed)


local_check()
mixed: list[int | tuple[int, int]] = [(0, 1), 2]
print(needle in mixed, inner not in mixed)
