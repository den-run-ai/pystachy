# a star import of this module runs at its import of cys_m, which names late(), bound below
import cys_m

Y = 2


def late() -> int:
    return 7
