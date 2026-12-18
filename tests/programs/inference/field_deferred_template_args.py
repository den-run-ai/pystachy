# A class template's calls with different argument types, whose field each call's __init__ types
# at its first store: one specialization each, not one field joined across them.
class Box:
    def __init__(self, v):
        w = [v, v]
        self.items = w

    def first(self):
        return self.items[0]

    def count(self):
        return len(self.items)

print(Box(1).first(), Box("a").first(), Box(2.5).count(), type(Box(1).first()).__name__)
