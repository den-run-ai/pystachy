class Counter:
    def __init__(self) -> None:
        self.d = {}

    def update(self) -> int:
        previous = self.d.get(1, 0)
        self.d[1] = 42
        return previous


c = Counter()
print(c.update(), c.update())
