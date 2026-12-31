from enum import Enum, IntEnum

class Color(Enum):
    RED = 1
    GREEN = 2

class Level(IntEnum):
    LOW = 1
    HIGH = 5

class Light:
    def __init__(self, c: Color, lv: int) -> None:
        self.c = c
        self.lv = lv

l = Light(Color.GREEN, Level.HIGH)
print(l.c.name, l.lv, l.lv + 1, Level.HIGH > Level.LOW, list(Color))
