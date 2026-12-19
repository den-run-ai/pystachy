# empty containers in fields of an imported module's class: the fill the program compiles first types
# each, though a read is compiled before it (Box), or the program's own code fills it (Bag)
from fieldmods.holes import Bag, Box

b = Box()
print(b.total())
b.add(3)
print(b.total(), b.xs, b.index)
g = Bag()
g.items.append("a")
print(g.size(), g.items)
