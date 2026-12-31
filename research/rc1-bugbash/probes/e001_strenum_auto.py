from enum import StrEnum, auto

class Color(StrEnum):
    RED = auto()
    DARK_BLUE = auto()

print(Color.RED, Color.DARK_BLUE.value, Color("red") is Color.RED, f"{Color.RED}!", Color.RED + "x")
