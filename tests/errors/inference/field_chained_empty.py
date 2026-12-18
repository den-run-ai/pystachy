# error: cannot infer the types of fields 'a' and 'b', which a chained assignment gives one empty list; annotate them
# Two fields given one empty list by a chained assignment: a fill through either decides the type
# of the list that both hold, so neither is typed; CPython prints [1] [1] (#757)
class C:
    def __init__(self) -> None:
        self.a = self.b = []

    def add(self) -> None:
        self.a.append(1)


c = C()
c.add()
print(c.a, c.b)
