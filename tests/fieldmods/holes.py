# empty containers that a later call fills, or none does
# (tests/programs/imports/field_import_holes.py, tests/errors/inference/field_import_hole_unfilled.py)

class Box:
    def __init__(self) -> None:
        self.xs = []
        self.index = {}

    def total(self) -> int:
        return len(self.xs) + len(self.index)

    def add(self, x: int) -> None:
        self.xs.append(x)
        self.index[str(x)] = x


class Bag:
    def __init__(self) -> None:
        self.items = []

    def size(self) -> int:
        return len(self.items)
