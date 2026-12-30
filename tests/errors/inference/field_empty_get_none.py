# error: field_empty_get_none.py:7: error: cannot infer the type of field 'd', an empty dict so far, from .get(); annotate it (self.d: dict[K, V] = {})
class C:
    def __init__(self):
        self.d = {}

    def look(self, k):
        return self.d.get(k, None)


c = C()
print(c.look("x"))
