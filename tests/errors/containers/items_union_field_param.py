# error: items_union_field_param.py:9: error: expected int, got str (compiling Box.add(str) for the call at
# a field stored from a parameter: an annotation of that store would not type the caller's list,
# so the error names none
class Box:
    def __init__(self, items: list[int]) -> None:
        self.items = items

    def add(self, v):
        self.items.append(v)


b = Box([1])
b.add("x")
print(b.items)
