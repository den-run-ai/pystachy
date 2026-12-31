class Bag:
    def __init__(self) -> None:
        self.items: list[int] = []
    def __len__(self) -> int:
        return len(self.items)
    def __getitem__(self, i: int) -> int:
        return self.items[i]
    def __contains__(self, x: int) -> bool:
        return x in self.items
    def add(self, x: int) -> "Bag":
        self.items.append(x)
        return self

b = Bag().add(3).add(5)
print(len(b), b[1], 3 in b, 4 in b, bool(b))
