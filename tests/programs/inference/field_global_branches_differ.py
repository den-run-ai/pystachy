# A global that the branches of an if statement bind to values of different types types a
# field stored from it by the global's compiled type, at the field's first compiled store.
import sys

if sys.maxsize > 1:
    LIMIT = 10
else:
    LIMIT = "none"


class Box:
    def __init__(self) -> None:
        self.value = LIMIT


print(Box().value)
