# error: runtime-length tuple elements must be int, float, bool, str or their optional types, or objects of the program's classes (not exceptions or NamedTuples) (compiling Table.__init__() for the type of field 'rows'
# tuple(xs) of a list of lists is no runtime-length tuple, which holds no lists yet
class Table:
    def __init__(self, rows: list[list[int]]) -> None:
        self.rows = tuple(rows)


print(len(Table([[1], [2]]).rows))
