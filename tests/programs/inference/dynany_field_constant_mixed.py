# pystachy: dynamic-any
# A field stored from a constant whose value reads a display of items of different types,
# which this module holds as Any values: the display's first item does not type the field,
# its first compiled store does (no check that would raise TypeError)
VALUES = [1, 2.5]
VALUE = VALUES[1]


class C:
    def __init__(self) -> None:
        self.value = VALUE


print(C().value)
