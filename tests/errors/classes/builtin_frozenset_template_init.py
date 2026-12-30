# error: a class that derives from frozenset and whose __init__ has unannotated parameters is not supported: annotate them (Key.__init__)
class Key(frozenset[int]):
    def __init__(self, items) -> None:
        self.size = len(self)


print(Key([1]).size)
