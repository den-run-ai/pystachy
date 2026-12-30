# error: items_union_field.py:7: error: expected int, got float: 'self.vals' holds int items; annotate it with their union (self.vals: list[int | float] = ...)
class Acc:
    def __init__(self):
        self.vals = [1, 2]

    def add(self, v):
        self.vals.append(v)


a = Acc()
a.add(2.5)
print(a.vals)
