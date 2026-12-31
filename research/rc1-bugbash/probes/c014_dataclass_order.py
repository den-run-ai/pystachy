from dataclasses import dataclass, field

@dataclass(order=True)
class Item:
    priority: int
    name: str = field(compare=False)

items = [Item(3, "c"), Item(1, "a"), Item(2, "b")]
print([i.name for i in sorted(items)])
print(Item(1, "x") == Item(1, "y"), Item(1, "x") < Item(2, "a"))
