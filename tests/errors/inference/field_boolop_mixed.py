# error: expected int, got str (compiling Box.__init__() for the type of field 'value'
# n or s holds an int or a str: the field's first compiled store cannot give it one type
class Box:
    def __init__(self, n: int | None, s: str) -> None:
        self.value = n or s


print(Box(None, "x").value)
