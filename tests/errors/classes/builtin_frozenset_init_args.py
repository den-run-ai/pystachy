# error: frozenset.__init__() of a class that derives from frozenset takes no arguments
class Key(frozenset[int]):
    def __init__(self, items: list[int]) -> None:
        super().__init__(items)


print(Key([1]))
