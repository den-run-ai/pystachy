# error: object_field_narrow.py:12: error: the operator * of a value annotated object is not supported where no module opts in to dynamic Any: narrow a local that holds it with isinstance() first
# isinstance() narrows a local, not a field, whose value another statement may change; CPython
# prints 21
class Cell:
    def __init__(self, value: object) -> None:
        self.value: object = value


c = Cell(7)
if isinstance(c.value, int):
    print(
        c.value * 3
    )
