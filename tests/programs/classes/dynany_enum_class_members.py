# pystachy: dynamic-any
# A member or alias of an enum class held as an Any value, read as an attribute, and the
# AttributeError of a name the class does not have.
from enum import Enum
from typing import Any


class Shade(Enum):
    DARK = 1
    LIGHT = 2
    DIM = 1


class Tone(Enum):
    WARM = "w"


def read(k: Any) -> None:
    try:
        print(k.DARK, k.DARK is Shade.DARK, k.DIM is k.DARK, k.LIGHT.value, k.DARK.name)
    except AttributeError as e:
        print("AttributeError", e)
    try:
        print(k.WARM, k.WARM.value)
    except AttributeError as e:
        print("AttributeError", e)


read(Shade)
read(Tone)
read(1)
