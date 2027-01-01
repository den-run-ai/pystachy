# The module whose code imports cys_o, which star-imports it back (#2300): RESULT, bound
# after that import, is no constant.
EARLY = "early"
from cys_o import *
RESULT = seen
