from enum import Enum, auto

class Dir(Enum):
    N = auto()
    E = auto()
    S = auto()
    W = auto()
    def turn(self) -> "Dir":
        ms = list(Dir)
        return ms[(ms.index(self) + 1) % 4]

print(Dir.N.turn(), Dir.W.turn().name, Dir["S"].value, Dir(2))
