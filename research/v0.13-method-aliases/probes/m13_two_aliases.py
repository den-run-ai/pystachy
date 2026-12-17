class C:
    def __init__(self, n: int) -> None:
        self.n = n

    def size(self) -> int:
        return self.n

    __len__ = size
    count = size


c = C(4)
print(len(c), c.count(), c.size(), c.__len__())
