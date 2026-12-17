class Item:
    def __init__(self, n: int) -> None:
        self.n = n


class Box:
    def __init__(self) -> None:
        self.items = []


def reset(b):
    b.items = []
    return {}


b = Box()
unused = reset(b)
b.items.append(Item(71))

for i in range(10000):
    temporary = Item(i)

print(b.items[0].n)
