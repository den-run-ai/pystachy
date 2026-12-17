# error: cannot infer the type of field 'items', an empty list so far, where it is read here before code that fills it; annotate it (self.items: T = ...)
from fieldmods.holes import Bag

g = Bag()
print(g.size())
