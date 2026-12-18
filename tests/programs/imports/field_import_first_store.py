# fields of an imported module's class that no syntax types: the store the program compiles first
# gives each its type, as in a class of the program itself
from fieldmods.first import Holder, Kinds, Late

k = Kinds([1, 2], [0, 1, 0])
k.add(3)
print(k.args, k.min_args, k.items)
e = Kinds(None, [1])
print(e.args, e.min_args, e.items)
h = Holder(5)
print(h.label, h.pairs)
lt = Late(4)
try:
    print(lt.seen)
except AttributeError as ex:
    print("AttributeError:", ex)
lt.start()
print(lt.seen)
