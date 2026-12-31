from enum import Enum

class Color(Enum):
    R = 1
    G = 2

class Palette:
    default = Color.R
    def pick(self) -> Color:
        return self.default

p = Palette()
print(p.pick())
Palette.default = Color.G
print(p.pick().name)
