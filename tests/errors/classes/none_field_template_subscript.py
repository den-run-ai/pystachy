# error: none_field_template_subscript.py:13: error: cannot infer the type of field 'best' from None here, before a value of another type is assigned to it; annotate it (self.best: T | None = None)
# (__bool__ subscripts the field before pick(), which gives it its value, is compiled: the read is
# an error, as it was before #2283's provisional reads)
class C:
    def __init__(self, a=None):
        self.items = [3, 1]
        self.best = None

    def pick(self):
        self.best = sorted([i for i in self.items])

    def __bool__(self):
        return self.best[0] > 0


c = C()
c.pick()
print(bool(c), c.best)
