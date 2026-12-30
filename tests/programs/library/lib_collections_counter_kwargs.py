# Counter(name=count, ...): a Counter of those counts, in order, as CPython's update() of its
# keyword arguments makes it (a compile-time rejection before)
from collections import Counter

inventory = Counter(apples=3, pears=2, plums=0)
print(inventory, inventory["apples"], inventory["kiwis"])
print(inventory.most_common(1), inventory.total(), sorted(inventory.elements()))
inventory.update("aab")
inventory.update({"pears": 1})
print(sorted(inventory.items()))
