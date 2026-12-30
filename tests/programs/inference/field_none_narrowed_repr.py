# A method of a class template compiled while a field has been given only None, read under a test
# that narrows the field to None, reads it as None there; a store compiled later gives the field
# a list, so that code is compiled again with the field's type, list[int] | None, as if
# annotated (#2283). (The class is a template for its __init__'s unannotated parameter, and its
# special method compiles is_active() before anything compiles prepare().)
# (a __repr__ that reads it through a method)
class TS:
    def __init__(self, graph=None):
        self._node2info = {}
        self._ready_nodes = None
        if graph is not None:
            for node in graph:
                self._node2info[node] = 0

    def prepare(self):
        self._ready_nodes = [i for i in self._node2info]

    def is_active(self):
        if self._ready_nodes is None:
            raise ValueError("prepare() first")
        return bool(self._ready_nodes)

    def __repr__(self):
        return "TS(" + str(self.is_active()) + ")"


ts = TS([2, 9])
ts.prepare()
print(ts._ready_nodes, ts.is_active(), repr(ts))
