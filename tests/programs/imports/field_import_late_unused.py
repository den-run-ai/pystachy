# Methods of an imported module's class that the program never calls are compiled only where
# called, as without fields they assign: a reflection reads those attributes as absent (#118)
import copy

from fieldmods.unused_late import C

c = C()
print(hasattr(c, "x"), vars(c))
print(copy.deepcopy(c).n, copy.copy(c).n, hasattr(c.keep(), "x"))
