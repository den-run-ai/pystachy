# error: field_empty_dict_read_first.py:8: error: cannot infer the type of field 'd', an empty dict so far, where it is read here before code that fills it; annotate it (self.d: dict[K, V] = {})
# a read of the field (k not in self.d) before the code that fills it: the error names the annotation
class G:
    def __init__(self):
        self.d = {}

    def add(self, k, v):
        if k not in self.d:
            self.d[k] = []
        self.d[k].append(v)


g = G()
g.add("a", 1)
print(g.d)
