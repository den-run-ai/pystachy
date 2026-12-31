from enum import Enum, IntEnum

class A(Enum):
    X = 1
class B(IntEnum):
    X = 1

print(A.X == 1, B.X == 1, A.X is A(1), B.X < 2, sorted([B.X, 0]), A.X.name, repr(A.X))
