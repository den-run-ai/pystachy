class Range2:
    def __init__(self, n: int) -> None:
        self.i = 0
        self.n = n
    def __iter__(self) -> "Range2":
        return self
    def __next__(self) -> int:
        if self.i >= self.n:
            raise StopIteration
        self.i += 1
        return self.i * 2

print(list(Range2(3)), sum(Range2(4)), [x for x in Range2(2)])
