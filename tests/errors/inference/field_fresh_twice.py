# error: cannot infer the type of an empty list; add a type annotation (xs: list[T] = [], or -> list[T] on a function returning the list)
class Pair:
    def __init__(self, items):
        self.a = items
        self.b = items


p = Pair([])
p.a.append(1)
print(p.b)
