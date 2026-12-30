# error: parameter 'k' of E.__init__() needs a type annotation: it is passed int here and K at
# (an IntEnum member stays a member: no int parameter takes it without an annotation)
from enum import IntEnum


class K(IntEnum):
    A = 1


class E(Exception):
    def __init__(self, k):
        self.k = k


print(E(K.A).k, E(2).k)
