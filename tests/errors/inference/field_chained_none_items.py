# error: cannot infer the types of fields 'a' and 'b', which a chained assignment gives one empty list of None items; annotate them
# Two fields given one list of None items by a chained assignment; CPython prints ['s', None] (#757)
class C:
    def __init__(self) -> None:
        self.a = self.b = [None] * 2

    def put(self) -> None:
        self.b[0] = "s"


c = C()
c.put()
print(c.a)
