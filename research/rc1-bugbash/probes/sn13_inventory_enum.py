from enum import Enum

class Category(Enum):
    FRUIT = "fruit"
    TOOL = "tool"

inventory = [("apple", Category.FRUIT, 3), ("hammer", Category.TOOL, 1), ("pear", Category.FRUIT, 5)]
totals = {}
for name, cat, qty in inventory:
    totals[cat.value] = totals.get(cat.value, 0) + qty
print(totals)
