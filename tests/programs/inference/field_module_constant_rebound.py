# A module global that statements bind to values of different types is no constant: a field
# stored from it takes the global's compiled type at its first compiled store.
LIMIT = 10


class Box:
    def __init__(self) -> None:
        self.cap = LIMIT


LIMIT = "twenty"
print(Box().cap)
