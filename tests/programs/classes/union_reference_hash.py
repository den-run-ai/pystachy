# hash() of a union of classes is its object's: by identity, by its class's __hash__, or
# CPython's TypeError for an object of a class that defines __eq__ alone


class Named:
    def __init__(self, name: str) -> None:
        self.name = name

    def __hash__(self) -> int:
        return len(self.name)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Named) and other.name == self.name


class Plain:
    pass


class Other:
    pass


class Compared:
    def __init__(self, n: int) -> None:
        self.n = n

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Compared) and other.n == self.n


def either(v: Named | Plain) -> int:
    return hash(v)


def identities(v: Plain | Other) -> int:
    return hash(v)


def unhashable(v: Compared | int) -> int:
    return hash(v)


def optional(v: Named | Plain | None) -> int:
    return hash(v)


plain = Plain()
other = Other()
print(either(Named("abc")), either(plain) == hash(plain))
print(identities(plain) == hash(plain), identities(other) == hash(other), identities(plain) == identities(other))
print(optional(Named("ab")), optional(plain) == hash(plain), optional(None) == hash(None))
print(unhashable(3))
try:
    print(unhashable(Compared(1)))
except TypeError as e:
    print("TypeError:", e)
