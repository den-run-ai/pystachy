# A star import of a module whose code still runs, taking a name bound only after it.
from cys_d import *

print("c", P)
try:
    print(Q)
except NameError as e:
    print("NameError:", e)
