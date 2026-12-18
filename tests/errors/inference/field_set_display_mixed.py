# error: expected int, got str (compiling Seen.__init__() for the type of field 'items'
# A set display types its field only where all its items have one type.
class Seen:
    def __init__(self) -> None:
        self.items = {1, "a"}


print(len(Seen().items))
