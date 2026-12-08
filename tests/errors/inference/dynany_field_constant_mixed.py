# error: dynany_field_constant_mixed.py:12: error: cannot infer the type of field 'value'; annotate it (self.value: T = ...)
# pystachy: dynamic-any
# A field stored from a constant whose value reads a display of items of different types,
# which this module holds as Any values: the display's first item does not type the field,
# so the field needs an annotation (rather than a check that would raise TypeError)
VALUES = [1, 2.5]
VALUE = VALUES[1]


class C:
    def __init__(self) -> None:
        self.value = VALUE


print(C().value)
