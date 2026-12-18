# a class whose methods assign attributes __init__ does not, which the program never calls: one
# calls a function no module defines, which only a call of that method would find
import copy


class C:
    def __init__(self) -> None:
        self.n = 1

    def unused(self) -> None:
        self.x = 1
        unknown()

    def keep(self) -> "C":
        return copy.copy(self)
