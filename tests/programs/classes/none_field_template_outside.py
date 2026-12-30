# #2283: a class template's field given None by __init__ and a list by code outside the class.
class Box:
    def __init__(self, tag=None):
        self.tag = tag
        self.items = None

    def ready(self):
        if self.items is None:
            raise ValueError("no items")
        return bool(self.items)

    def __bool__(self):
        return self.ready()


b = Box("x")
b.items = [n for n in range(3)]
print(b.items, b.ready(), bool(b))
