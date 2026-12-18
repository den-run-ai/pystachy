# hash() of a tuple that holds a union with objects mixes its items' hashes as CPython's
# tuple hash does, also in a tuple among its items


class Key:
    def __init__(self, n: int) -> None:
        self.n = n

    def __hash__(self) -> int:
        return self.n + 100

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Key) and other.n == self.n


class Plain:
    pass


def pair(v: Key | int | str, name: str) -> int:
    return hash((v, name))


def nested(v: Key | int, w: Plain | str | None) -> int:
    return hash((1, (v, w), "k"))


def numbers(v: Key | int | float | bool, n: int) -> int:
    return hash((v, n))


print(pair(Key(3), "p") == hash((Key(3), "p")), pair(4, "i") == hash((4, "i")), pair("a", "s") == hash(("a", "s")))
print(pair(4, "i") == pair(5, "i"), pair(Key(1), "x") == pair(Key(1), "x"), pair(Key(1), "x") == pair(Key(2), "x"))
plain = Plain()
print(nested(Key(1), plain) == hash((1, (Key(1), plain), "k")), nested(3, "x") == hash((1, (3, "x"), "k")))
print(nested(3, None) == hash((1, (3, None), "k")), nested(3, None) == nested(3, "x"))
print(numbers(Key(2), 3), numbers(5, 3), numbers(2.5, 3), numbers(True, 3), numbers(Key(2), 3) == hash((102, 3)))
