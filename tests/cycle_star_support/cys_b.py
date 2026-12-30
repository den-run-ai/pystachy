# from cys_a import * while cys_a's code runs `import cys_b`: the names cys_a has bound so far.
Y = 0
from cys_a import *

print(X, NAME, early(), Y)


def later() -> int:
    return X + Y
