# error: cannot infer the type of field 'rows', an empty list so far, from .append() of an empty container
# Appending an empty list to a field given [] shows nothing of what either holds: an annotation
# of the field does (#118)
class Grid:
    def __init__(self) -> None:
        self.rows = []


g = Grid()
g.rows.append([])
print(g.rows)
