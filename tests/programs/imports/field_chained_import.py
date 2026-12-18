# An imported module's class whose __init__ gives two fields one value by a chained assignment:
# both are its fields (#757)
from chained_pair import Pair

p = Pair(4)
p.hi = 9
print(p.lo, p.hi, vars(p))
