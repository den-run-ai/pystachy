# from cys_n import * while cys_n still runs the import of this module (#2300).
from cys_n import *
seen = sorted(k for k in dir() if k.isupper())
