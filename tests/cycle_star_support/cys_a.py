# The module a star import in an import cycle reads while its code still runs (#2285).
X = 1
NAME = "a"


def early() -> str:
    return "early"


import cys_b

Y = 2


def late() -> str:
    return "late"


class Late:
    pass
